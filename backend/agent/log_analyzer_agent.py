"""
Agno Log Analyzer Agent — 核心 Agent 定义。

使用 Agno 框架创建一个具备工具链的 AI Agent，
用于分析 RunDeck 任务执行日志并输出结构化诊断报告。
"""
import json
import logging
from typing import Optional

from agno.agent import Agent
from agno.models.openai import OpenAIChat

from agent.prompts import SYSTEM_PROMPT
from agent.tools import (
    read_job_description,
    grep_log,
    get_log_tail,
    get_execution_history,
    get_log_stats,
)
from config import settings

logger = logging.getLogger(__name__)


def _build_model():
    """根据配置构建 LLM 模型实例。"""
    provider = settings.llm_provider.lower()
    model_id = settings.llm_model

    if provider == "openai":
        return OpenAIChat(
            id=model_id,
            api_key=settings.openai_api_key,
            base_url=settings.llm_base_url,
            role_map={
                "system": "system",
                "user": "user",
                "assistant": "assistant",
                "tool": "tool",
            }
        )
    else:
        # 默认 fallback 到 OpenAI
        logger.warning(f"Unknown LLM provider '{provider}', falling back to OpenAI")
        return OpenAIChat(
            id=model_id,
            api_key=settings.openai_api_key,
            base_url=settings.llm_base_url,
            role_map={
                "system": "system",
                "user": "user",
                "assistant": "assistant",
                "tool": "tool",
            }
        )


def create_log_analyzer_agent() -> Agent:
    """创建并返回 Log Analyzer Agent 实例。"""
    model = _build_model()

    agent = Agent(
        name="RunDeck Log Analyzer",
        model=model,
        instructions=SYSTEM_PROMPT,
        tools=[
            read_job_description,
            grep_log,
            get_log_tail,
            get_execution_history,
            get_log_stats,
        ],
        markdown=False,  # 我们需要纯 JSON 输出
    )

    logger.info(f"Log Analyzer Agent created with model: {model}")
    return agent


async def analyze_execution(
    exec_id: int,
    job_id: str,
    project: str,
    status: str,
    context: Optional[str] = None,
) -> dict:
    """
    调用 Agent 分析一次执行记录。

    Args:
        exec_id: RunDeck 执行 ID
        job_id: Job UUID
        project: 项目名
        status: RunDeck 原始状态 (succeeded/failed/aborted)
        context: 可选的额外上下文

    Returns:
        结构化诊断报告 dict
    """
    agent = create_log_analyzer_agent()

    user_message = (
        f"请分析以下 RunDeck 任务的执行情况：\n"
        f"- 执行 ID: {exec_id}\n"
        f"- Job ID: {job_id}\n"
        f"- 项目: {project}\n"
        f"- RunDeck 原始状态: {status}\n"
    )
    if context:
        user_message += f"- 额外上下文: {context}\n"

    user_message += "\n请使用你的工具链进行分析，并输出 JSON 格式的诊断报告。"

    logger.info(f"Agent analyzing exec_id={exec_id}, job_id={job_id}")

    try:
        response = await agent.arun(user_message)
        content = response.content

        # 尝试从 Agent 的回复中提取 JSON
        report = _extract_json(content)
        if report:
            logger.info(f"Agent analysis complete: status={report.get('status')}")
            return report
        else:
            logger.warning(f"Agent returned non-JSON response. Raw content: {content}")
            return {
                "status": status if status in ("succeeded", "failed") else "alert",
                "confidence": 0.5,
                "summary": f"Agent 分析完成但返回格式异常，原始状态: {status}",
                "root_cause": None,
                "suggestion": "请人工检查日志",
                "evidence": [content[:500] if content else "无输出"],
            }
    except Exception as e:
        logger.error(f"Agent analysis failed: {e}", exc_info=True)
        return {
            "status": status if status in ("succeeded", "failed") else "failed",
            "confidence": 0.1,
            "summary": f"Agent 分析过程出错: {str(e)}",
            "root_cause": str(e),
            "suggestion": "Agent 调用失败，请检查 LLM API Key 配置",
            "evidence": [],
        }


def _extract_json(text: str) -> Optional[dict]:
    """从 Agent 输出文本中提取 JSON 对象。"""
    if not text:
        return None

    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试从 markdown code block 中提取
    import re
    json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass

    # 尝试找到第一个 { ... } 块
    brace_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
    if brace_match:
        try:
            return json.loads(brace_match.group(0))
        except json.JSONDecodeError:
            pass

    return None
