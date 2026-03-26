"""
Agent HTTP API — 供外部 Agent 或前端调用的分析接口。
"""
import logging
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from agent.log_analyzer_agent import analyze_execution

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/agent", tags=["agent"])


class AnalyzeRequest(BaseModel):
    """分析请求体"""
    exec_id: int
    job_id: str
    project: str
    status: str = "unknown"
    context: Optional[str] = None


class DiagnosticReport(BaseModel):
    """诊断报告"""
    status: str
    confidence: float
    summary: str
    root_cause: Optional[str] = None
    suggestion: str
    evidence: list[str] = []


@router.post("/analyze", response_model=DiagnosticReport)
async def api_analyze(req: AnalyzeRequest):
    """
    触发 Agent 分析指定的 RunDeck 执行记录。

    可由以下方式调用：
    - 外部 Agent 通过 HTTP POST
    - 前端页面上的「AI 分析」按钮
    - Webhook 链路自动触发
    """
    logger.info(f"Agent analyze request: exec_id={req.exec_id}, job_id={req.job_id}")

    report = await analyze_execution(
        exec_id=req.exec_id,
        job_id=req.job_id,
        project=req.project,
        status=req.status,
        context=req.context,
    )

    return DiagnosticReport(**report)
