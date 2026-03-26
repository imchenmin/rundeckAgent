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
from services.execution_service import execution_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/webhook", tags=["webhook"])


class WebhookPayload(BaseModel):
    """Webhook payload from RunDeck notification plugin."""
    execution_id: Optional[int] = None

    class Config:
        extra = "allow"


@router.post("/rundeck")
async def receive_rundeck_webhook(
    request: Request,
):
    """
    Receive webhook from RunDeck on job completion.
    """
    try:
        raw_body = await request.json()
    except Exception:
        return {"status": "error", "reason": "invalid json"}

    logger.info("Webhook received: %s", raw_body)

    # Parse execution ID – RunDeck webhook plugins have varying formats
    exec_id = _extract_exec_id(raw_body)
    
    if not exec_id:
        logger.warning("Webhook missing execution ID, skipping")
        return {"status": "skipped", "reason": "missing execution id"}

    # 使用统一的执行处理服务
    await execution_service.process_execution(exec_id)

    return {"status": "ok", "exec_id": exec_id}


def _extract_exec_id(raw: dict) -> Optional[int]:
    """Try to extract execution ID from various webhook formats."""
    # RunDeck Advanced Webhook plugin format
    execution = raw.get("execution", raw)
    eid = (
        execution.get("id")
        or execution.get("execution_id")
        or raw.get("id")
    )
    try:
        return int(eid) if eid is not None else None
    except (ValueError, TypeError):
        return None
