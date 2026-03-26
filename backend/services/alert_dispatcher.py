"""Alert dispatcher – sends notifications via WebSocket, WeChat Work, and Email."""

import json
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

import httpx

from config import settings

logger = logging.getLogger(__name__)


class AlertDispatcher:
    """Dispatch alerts to multiple channels."""

    def __init__(self):
        self._ws_connections: set = set()  # managed externally via ws.py

    async def dispatch(
        self,
        project: str,
        job_name: str,
        exec_id: int,
        status: str,
        alert_reason: Optional[str],
        operator: Optional[str] = None,
    ):
        """Send alert to all configured channels."""
        payload = {
            "type": "execution_update",
            "project": project,
            "job_name": job_name,
            "exec_id": exec_id,
            "status": status,
            "alert_reason": alert_reason,
            "operator": operator,
        }

        # 1. WebSocket broadcast (always)
        await self.broadcast_ws(payload)

        # 2. WeChat Work (only on alert/failed)
        if status in ("alert", "failed") and settings.wechat_webhook_url:
            await self.send_wechat(payload)

        # 3. Email (only on alert/failed)
        if status in ("alert", "failed") and settings.smtp_host and settings.email_recipients:
            await self.send_email(payload)

    async def broadcast_ws(self, payload: dict):
        """Broadcast to all connected WebSocket clients."""
        message = json.dumps(payload, ensure_ascii=False)
        dead = set()
        for ws in self._ws_connections:
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        self._ws_connections -= dead

    async def send_wechat(self, payload: dict):
        """Send alert to WeChat Work webhook."""
        title = f"⚠️ RunDeck 异常告警"
        content = (
            f"**项目**: {payload['project']}\n"
            f"**任务**: {payload['job_name']}\n"
            f"**执行ID**: {payload['exec_id']}\n"
            f"**状态**: {payload['status']}\n"
            f"**原因**: {payload.get('alert_reason', '未知')}\n"
        )
        if payload.get("operator"):
            content += f"**操作人**: {payload['operator']}\n"

        body = {
            "msgtype": "markdown",
            "markdown": {"content": f"### {title}\n{content}"},
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(settings.wechat_webhook_url, json=body)
                resp.raise_for_status()
                logger.info("WeChat alert sent for exec %s", payload["exec_id"])
        except Exception as e:
            logger.error("Failed to send WeChat alert: %s", e)

    async def send_email(self, payload: dict):
        """Send alert email via SMTP."""
        subject = f"[RunDeck Alert] {payload['project']} / {payload['job_name']}"
        body = (
            f"项目: {payload['project']}\n"
            f"任务: {payload['job_name']}\n"
            f"执行ID: {payload['exec_id']}\n"
            f"状态: {payload['status']}\n"
            f"原因: {payload.get('alert_reason', '未知')}\n"
        )
        if payload.get("operator"):
            body += f"操作人: {payload['operator']}\n"

        recipients = [r.strip() for r in settings.email_recipients.split(",") if r.strip()]
        if not recipients:
            return

        msg = MIMEMultipart()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_user or "rundeck-agent@noreply.com"
        msg["To"] = ", ".join(recipients)
        msg.attach(MIMEText(body, "plain", "utf-8"))

        try:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port) as smtp:
                if settings.smtp_user and settings.smtp_password:
                    smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
                logger.info("Email alert sent for exec %s", payload["exec_id"])
        except Exception as e:
            logger.error("Failed to send email alert: %s", e)


alert_dispatcher = AlertDispatcher()
