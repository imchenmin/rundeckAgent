"""Daily report generation and delivery."""

import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from models.execution import Execution
from services.alert_dispatcher import alert_dispatcher
from config import settings

logger = logging.getLogger(__name__)


class DailyReportService:
    """Generate and send daily execution summary report."""

    async def generate_and_send(self, db: AsyncSession):
        """Generate today's report and send via email / WeChat."""
        today = datetime.utcnow().date()
        yesterday = today - timedelta(days=1)

        today_stats = await self._get_day_stats(db, today)
        yesterday_stats = await self._get_day_stats(db, yesterday)
        operator_stats = await self._get_operator_stats(db, today)
        alerts = await self._get_alerts(db, today)

        report = self._format_report(today, today_stats, yesterday_stats, operator_stats, alerts)

        # Send via email
        if settings.smtp_host and settings.email_recipients:
            await self._send_email_report(report, today)

        # Send via WeChat
        if settings.wechat_webhook_url:
            await self._send_wechat_report(report)

        logger.info("Daily report sent for %s", today)

    async def _get_day_stats(self, db: AsyncSession, day) -> dict:
        """Get execution stats for a specific day."""
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)

        total = await db.scalar(
            select(func.count(Execution.id)).where(
                and_(Execution.created_at >= start, Execution.created_at < end)
            )
        )
        succeeded = await db.scalar(
            select(func.count(Execution.id)).where(
                and_(
                    Execution.created_at >= start,
                    Execution.created_at < end,
                    Execution.status == "succeeded",
                )
            )
        )
        failed = await db.scalar(
            select(func.count(Execution.id)).where(
                and_(
                    Execution.created_at >= start,
                    Execution.created_at < end,
                    Execution.status.in_(["failed", "alert"]),
                )
            )
        )
        return {"total": total or 0, "succeeded": succeeded or 0, "failed": failed or 0}

    async def _get_operator_stats(self, db: AsyncSession, day) -> list[dict]:
        """Get per-operator execution stats for today."""
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)

        result = await db.execute(
            select(
                Execution.operator,
                func.count(Execution.id).label("total"),
                func.count(Execution.id)
                .filter(Execution.status == "succeeded")
                .label("succeeded"),
                func.count(Execution.id)
                .filter(Execution.status.in_(["failed", "alert"]))
                .label("failed"),
            )
            .where(and_(Execution.created_at >= start, Execution.created_at < end))
            .group_by(Execution.operator)
        )
        return [
            {
                "operator": row.operator or "未知",
                "total": row.total,
                "succeeded": row.succeeded,
                "failed": row.failed,
            }
            for row in result.all()
        ]

    async def _get_alerts(self, db: AsyncSession, day) -> list[Execution]:
        """Get alert/failed executions for today."""
        start = datetime.combine(day, datetime.min.time())
        end = start + timedelta(days=1)

        result = await db.execute(
            select(Execution)
            .where(
                and_(
                    Execution.created_at >= start,
                    Execution.created_at < end,
                    Execution.status.in_(["failed", "alert"]),
                )
            )
            .order_by(Execution.created_at.desc())
        )
        return list(result.scalars().all())

    def _format_report(
        self,
        day,
        today_stats: dict,
        yesterday_stats: dict,
        operator_stats: list[dict],
        alerts: list[Execution],
    ) -> str:
        """Format daily report as text."""
        lines = [
            f"📊 RunDeck 每日汇报 — {day.strftime('%Y-%m-%d')}",
            "",
            "═══ 执行概览 ═══",
            f"  总执行数: {today_stats['total']}  (昨日: {yesterday_stats['total']}, 变化: {today_stats['total'] - yesterday_stats['total']:+d})",
            f"  ✅ 成功:  {today_stats['succeeded']}  (昨日: {yesterday_stats['succeeded']})",
            f"  ❌ 异常:  {today_stats['failed']}  (昨日: {yesterday_stats['failed']})",
            "",
        ]

        if operator_stats:
            lines.append("═══ 操作人统计 ═══")
            for op in operator_stats:
                lines.append(
                    f"  {op['operator']}: 总计 {op['total']} 次, "
                    f"成功 {op['succeeded']}, 异常 {op['failed']}"
                )
            lines.append("")

        if alerts:
            lines.append("═══ 异常事件 ═══")
            for a in alerts[:20]:  # limit to 20
                t = a.created_at.strftime("%H:%M") if a.created_at else "??"
                lines.append(f"  {t}  {a.project}/{a.job_name} — {a.alert_reason or '未知原因'}")
            lines.append("")

        return "\n".join(lines)

    async def _send_email_report(self, report: str, day):
        """Send report via email."""
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart

        recipients = [r.strip() for r in settings.email_recipients.split(",") if r.strip()]
        if not recipients:
            return

        msg = MIMEMultipart()
        msg["Subject"] = f"[RunDeck 日报] {day.strftime('%Y-%m-%d')}"
        msg["From"] = settings.smtp_user or "rundeck-agent@noreply.com"
        msg["To"] = ", ".join(recipients)
        msg.attach(MIMEText(report, "plain", "utf-8"))

        try:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port) as smtp:
                if settings.smtp_user and settings.smtp_password:
                    smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
        except Exception as e:
            logger.error("Failed to send daily report email: %s", e)

    async def _send_wechat_report(self, report: str):
        """Send report via WeChat Work."""
        import httpx

        body = {
            "msgtype": "markdown",
            "markdown": {"content": report},
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(settings.wechat_webhook_url, json=body)
                resp.raise_for_status()
        except Exception as e:
            logger.error("Failed to send daily report via WeChat: %s", e)


daily_report_service = DailyReportService()
