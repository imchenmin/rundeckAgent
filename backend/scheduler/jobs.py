"""Scheduler jobs – daily report and other periodic tasks."""

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from db.database import async_session
from services.execution_service import execution_service
from services.rundeck_client import rundeck_client
from config import settings

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def sync_executions_task():
    """定期拉取所有项目的最近执行记录并同步到本地数据库。"""
    logger.info("Starting execution sync from RunDeck...")
    try:
        # 获取所有项目
        projects = await rundeck_client.list_projects()
        
        for project in projects:
            project_name = project.get("name")
            logger.debug(f"Syncing executions for project: {project_name}")
            
            # 拉取该项目最近 20 条记录
            data = await rundeck_client.list_executions(project_name, max_results=20)
            executions = data.get("executions", [])
            
            for rd_exec in executions:
                exec_id = rd_exec.get("id")
                # 只有 "succeeded" 或 "failed" (即已结束) 的任务才同步
                # 如果是 "running"，我们等下一次轮询
                if rd_exec.get("status") in ("succeeded", "failed"):
                    await execution_service.process_execution(exec_id)
                    
    except Exception as e:
        logger.error(f"Execution sync task failed: {e}", exc_info=True)
    
    logger.info("Execution sync completed.")


async def run_daily_report():
    """Generate and send daily execution report."""
    logger.info("Running daily report...")
    async with async_session() as db:
        await daily_report_service.generate_and_send(db)
    logger.info("Daily report completed.")


def setup_scheduler():
    """Configure and start the scheduler."""
    # 每日报表
    scheduler.add_job(
        run_daily_report,
        "cron",
        hour=settings.daily_report_hour,
        minute=settings.daily_report_minute,
        id="daily_report",
        replace_existing=True,
    )
    
    # 执行同步 (每 2 分钟拉一次)
    scheduler.add_job(
        sync_executions_task,
        "interval",
        minutes=2,
        id="exec_sync",
        replace_existing=True,
    )
    
    scheduler.start()
    logger.info(
        "Scheduler started. Daily report at %02d:%02d, Sync interval: 2m",
        settings.daily_report_hour,
        settings.daily_report_minute,
    )
