"""
Execution Service – 集中处理 RunDeck 执行记录的业务逻辑。

无论数据是通过 Webhook “推”过来的，还是通过定时任务“拉”过来的，
最终都通过本服务进行统一处理：拉取详情 -> 拉取日志 -> AI 分析 -> 入库 -> 告警。
"""
import logging
from datetime import datetime
from typing import Optional, Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.database import async_session
from models.execution import Execution
from services.rundeck_client import rundeck_client
from services.alert_dispatcher import alert_dispatcher
from agent.log_analyzer_agent import analyze_execution

logger = logging.getLogger(__name__)


class ExecutionService:
    """处理执行记录的核心服务"""

    async def process_execution(self, exec_id: int, db: Optional[AsyncSession] = None) -> Optional[Execution]:
        """
        处理单条执行记录的全流程。

        Args:
            exec_id: RunDeck 的执行 ID
            db: 可选的数据库会话。如果不提供，将自行创建。
        """
        # 0. 检查是否已经处理过（幂等性）
        if db:
            existing = await self._get_execution_by_rd_id(db, exec_id)
            if existing:
                return existing

        # 如果没传 db，我们需要自己开一个 session
        if db is None:
            async with async_session() as session:
                existing = await self._get_execution_by_rd_id(session, exec_id)
                if existing:
                    return existing
                return await self._do_process(session, exec_id)
        else:
            return await self._do_process(db, exec_id)

    async def _do_process(self, db: AsyncSession, exec_id: int) -> Optional[Execution]:
        """实际执行处理逻辑"""
        try:
            # 1. 获取执行详情
            exec_detail = await rundeck_client.get_execution(exec_id)
            
            project = exec_detail.get("project", "unknown")
            job_info = exec_detail.get("job", {})
            job_id = job_info.get("id", "unknown")
            job_name = job_info.get("name", "unknown")
            rd_status = exec_detail.get("status", "unknown")
            operator = exec_detail.get("user", "system")

            started_at = self._parse_ts(exec_detail.get("date-started", {}).get("date"))
            ended_at = self._parse_ts(exec_detail.get("date-ended", {}).get("date"))

            # 2. 调用 AI Agent 进行对日志分析
            # 注意：analyze_execution 内部会根据需要通过工具拉取日志片段
            analysis = await analyze_execution(
                exec_id=exec_id,
                job_id=job_id,
                project=project,
                status=rd_status
            )

            status = analysis.get("status", rd_status)
            alert_reason = analysis.get("summary", "AI 分析完成")
            log_summary = "\n".join(analysis.get("evidence", []))

            # 3. 创建并保存记录
            execution = Execution(
                rundeck_exec_id=exec_id,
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

            # 4. 分发告警（如果是异常或失败）
            await alert_dispatcher.dispatch(
                project=project,
                job_name=job_name,
                exec_id=exec_id,
                status=status,
                alert_reason=alert_reason,
                operator=operator,
            )

            logger.info(f"Processed execution {exec_id}: status={status}")
            return execution

        except Exception as e:
            logger.error(f"Error processing execution {exec_id}: {e}", exc_info=True)
            return None

    async def _get_execution_by_rd_id(self, db: AsyncSession, rd_exec_id: int) -> Optional[Execution]:
        """根据 RunDeck ID 查找本地记录"""
        result = await db.execute(
            select(Execution).where(Execution.rundeck_exec_id == rd_exec_id)
        )
        return result.scalar_one_or_none()

    def _parse_ts(self, ts_str: Optional[str]) -> Optional[datetime]:
        """解析 RunDeck 时间戳字符串"""
        if not ts_str:
            return None
        try:
            # RunDeck 格式: 2024-01-15T10:30:00Z
            dt_utc = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            return dt_utc.astimezone().replace(tzinfo=None)
        except (ValueError, AttributeError):
            return None


# 单例
execution_service = ExecutionService()
