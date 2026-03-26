"""Scheduler jobs – daily report and other periodic tasks."""

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from db.database import async_session
from services.daily_report import daily_report_service
from config import settings

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def run_daily_report():
    """Generate and send daily execution report."""
    logger.info("Running daily report...")
    async with async_session() as db:
        await daily_report_service.generate_and_send(db)
    logger.info("Daily report completed.")


def setup_scheduler():
    """Configure and start the scheduler."""
    scheduler.add_job(
        run_daily_report,
        "cron",
        hour=settings.daily_report_hour,
        minute=settings.daily_report_minute,
        id="daily_report",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        "Scheduler started. Daily report at %02d:%02d",
        settings.daily_report_hour,
        settings.daily_report_minute,
    )
