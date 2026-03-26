"""Webhook receiver – accepts notifications from RunDeck."""

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from models.execution import Execution
from services.rundeck_client import rundeck_client
from services.log_analyzer import log_analyzer
from services.alert_dispatcher import alert_dispatcher

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/webhook", tags=["webhook"])


class WebhookPayload(BaseModel):
    """Webhook payload from RunDeck notification plugin."""

    execution_id: Optional[int] = None
    job_id: Optional[str] = None
    job_name: Optional[str] = None
    project: Optional[str] = None
    status: Optional[str] = None
    user: Optional[str] = None
    started: Optional[str] = None
    ended: Optional[str] = None

    # RunDeck sends various formats; we handle both structured and raw
    class Config:
        extra = "allow"


@router.post("/rundeck")
async def receive_rundeck_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Receive webhook from RunDeck on job completion.

    Flow: receive → fetch log → analyze → store → alert if needed.
    """
    raw_body = await request.json()
    logger.info("Webhook received: %s", raw_body)

    # Parse payload – RunDeck webhook plugins have varying formats
    payload = _parse_webhook_payload(raw_body)
    if not payload.execution_id:
        logger.warning("Webhook missing execution_id, skipping")
        return {"status": "skipped", "reason": "missing execution_id"}

    try:
        # 1. Fetch execution details from RunDeck
        exec_detail = await rundeck_client.get_execution(payload.execution_id)

        project = payload.project or exec_detail.get("project", "unknown")
        job_info = exec_detail.get("job", {})
        job_id = payload.job_id or job_info.get("id", "unknown")
        job_name = payload.job_name or job_info.get("name", "unknown")
        rd_status = payload.status or exec_detail.get("status", "unknown")
        operator = payload.user or exec_detail.get("user", None)

        # Parse timestamps
        started_at = _parse_ts(exec_detail.get("date-started", {}).get("date"))
        ended_at = _parse_ts(exec_detail.get("date-ended", {}).get("date"))

        # 2. Fetch execution log
        log_text = await rundeck_client.get_execution_output_text(payload.execution_id)

        # 3. Analyze log with fingerprint engine
        status, alert_reason = await log_analyzer.analyze(
            db, job_id, log_text, rd_status
        )

        # 4. Create a short summary (first + last N lines)
        log_summary = _summarize_log(log_text)

        # 5. Store execution record
        execution = Execution(
            rundeck_exec_id=payload.execution_id,
            project=project,
            job_name=job_name,
            job_id=job_id,
            status=status,
            started_at=started_at,
            ended_at=ended_at,
            log_summary=log_summary,
            alert_reason=alert_reason,
            operator=operator,
        )
        db.add(execution)
        await db.commit()
        await db.refresh(execution)

        # 6. Dispatch alert
        await alert_dispatcher.dispatch(
            project=project,
            job_name=job_name,
            exec_id=payload.execution_id,
            status=status,
            alert_reason=alert_reason,
            operator=operator,
        )

        logger.info(
            "Webhook processed: exec=%s job=%s status=%s",
            payload.execution_id,
            job_name,
            status,
        )
        return {"status": "ok", "exec_id": payload.execution_id, "result": status}

    except Exception as e:
        logger.exception("Error processing webhook for exec %s", payload.execution_id)
        return {"status": "error", "detail": str(e)}


def _parse_webhook_payload(raw: dict) -> WebhookPayload:
    """Try to extract common fields from various webhook formats."""
    # RunDeck Advanced Webhook plugin format
    execution = raw.get("execution", raw)
    return WebhookPayload(
        execution_id=(
            execution.get("id")
            or execution.get("execution_id")
            or raw.get("id")
        ),
        job_id=execution.get("job", {}).get("id") or execution.get("job_id"),
        job_name=execution.get("job", {}).get("name") or execution.get("job_name"),
        project=execution.get("project") or raw.get("project"),
        status=execution.get("status") or raw.get("status"),
        user=execution.get("user") or raw.get("user"),
    )


def _parse_ts(ts_str: Optional[str]) -> Optional[datetime]:
    """Parse RunDeck timestamp string."""
    if not ts_str:
        return None
    try:
        # RunDeck format: 2024-01-15T10:30:00Z
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def _summarize_log(log_text: str, head: int = 5, tail: int = 10) -> str:
    """Create a short summary: first N lines + last N lines."""
    lines = log_text.strip().split("\n")
    if len(lines) <= head + tail:
        return log_text[:2000]
    summary_lines = lines[:head] + ["... (省略中间内容) ..."] + lines[-tail:]
    return "\n".join(summary_lines)[:2000]
