"""
Agent 工具链 — 提供给 Agno Agent 的 5 个工具函数。

这些工具让 Agent 能够：
1. 理解 Job 的业务语义（读描述文件）
2. 精准检索日志（grep 搜索）
3. 查看日志尾部（通常含错误信息）
4. 了解 Job 的历史执行情况
5. 快速统计日志的错误密度
"""
import re
import os
import yaml
import logging
from datetime import datetime, timedelta

from config import settings

logger = logging.getLogger(__name__)

# ── Job 描述文件的存放根目录 ────────────────────────────────────
JOB_DESC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "job_descriptions")


# ═══════════════════════════════════════════════════════════════════
# Tool 1: read_job_description
# ═══════════════════════════════════════════════════════════════════
def read_job_description(job_id: str) -> str:
    """读取指定 Job 的描述文件，了解它的用途、预期行为和已知问题。

    Args:
        job_id: RunDeck Job 的 UUID

    Returns:
        Job 描述文件的完整内容（YAML 格式），如果文件不存在则返回提示信息。
    """
    # 尝试精确匹配
    yaml_path = os.path.join(JOB_DESC_DIR, f"{job_id}.yaml")
    yml_path = os.path.join(JOB_DESC_DIR, f"{job_id}.yml")

    for path in [yaml_path, yml_path]:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            logger.info(f"Loaded job description from {path}")
            return content

    # 没有精确匹配，列出可用的描述文件
    available = []
    if os.path.isdir(JOB_DESC_DIR):
        available = [f for f in os.listdir(JOB_DESC_DIR) if f.endswith(('.yaml', '.yml'))]

    if available:
        return (
            f"未找到 Job ID '{job_id}' 的描述文件。\n"
            f"当前可用的 Job 描述文件：{', '.join(available)}\n"
            f"请根据 RunDeck 自身的状态信息和日志内容进行分析。"
        )
    return (
        f"未找到 Job ID '{job_id}' 的描述文件，且描述文件目录 '{JOB_DESC_DIR}' 为空。\n"
        f"请仅根据日志内容进行分析。"
    )


# ═══════════════════════════════════════════════════════════════════
# Tool 2: grep_log
# ═══════════════════════════════════════════════════════════════════
async def grep_log(exec_id: int, pattern: str, context_lines: int = 3) -> str:
    """在指定执行记录的日志中搜索关键词或正则表达式，返回匹配行及上下文。

    Args:
        exec_id: RunDeck 执行 ID
        pattern: 搜索的关键词或正则表达式
        context_lines: 每个匹配结果上下各显示几行上下文，默认3行

    Returns:
        匹配到的日志片段（含行号和上下文），如果没有匹配返回提示。
    """
    from services.rundeck_client import RundeckClient

    client = RundeckClient()
    try:
        log_text = await client.get_execution_log(exec_id)
    except Exception as e:
        return f"获取日志失败: {str(e)}"

    if not log_text:
        return "日志内容为空。"

    lines = log_text.split("\n")
    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error:
        # 如果不是有效的正则，当做普通字符串搜索
        regex = re.compile(re.escape(pattern), re.IGNORECASE)

    matches = []
    for i, line in enumerate(lines):
        if regex.search(line):
            start = max(0, i - context_lines)
            end = min(len(lines), i + context_lines + 1)
            snippet = []
            for j in range(start, end):
                marker = ">>>" if j == i else "   "
                snippet.append(f"{marker} L{j+1}: {lines[j]}")
            matches.append("\n".join(snippet))

    if not matches:
        return f"在日志中未找到匹配 '{pattern}' 的内容。日志共 {len(lines)} 行。"

    # 最多返回 10 个匹配
    result_count = len(matches)
    matches = matches[:10]
    header = f"共找到 {result_count} 处匹配（显示前 {len(matches)} 个）：\n"
    return header + "\n---\n".join(matches)


# ═══════════════════════════════════════════════════════════════════
# Tool 3: get_log_tail
# ═══════════════════════════════════════════════════════════════════
async def get_log_tail(exec_id: int, lines: int = 50) -> str:
    """获取指定执行记录的日志的最后 N 行。通常错误信息出现在日志末尾。

    Args:
        exec_id: RunDeck 执行 ID
        lines: 返回最后多少行，默认50行

    Returns:
        日志最后 N 行的内容。
    """
    from services.rundeck_client import RundeckClient

    client = RundeckClient()
    try:
        log_text = await client.get_execution_log(exec_id)
    except Exception as e:
        return f"获取日志失败: {str(e)}"

    if not log_text:
        return "日志内容为空。"

    all_lines = log_text.split("\n")
    total = len(all_lines)
    tail = all_lines[-lines:]
    numbered = [f"L{total - len(tail) + i + 1}: {line}" for i, line in enumerate(tail)]
    return f"日志共 {total} 行，以下是最后 {len(tail)} 行：\n" + "\n".join(numbered)


# ═══════════════════════════════════════════════════════════════════
# Tool 4: get_execution_history
# ═══════════════════════════════════════════════════════════════════
async def get_execution_history(job_id: str, days: int = 7) -> str:
    """查看指定 Job 近 N 天的执行历史，帮助判断问题是偶发还是频发。

    Args:
        job_id: RunDeck Job 的 UUID
        days: 查看最近多少天的历史，默认7天

    Returns:
        包含成功/失败次数、每次执行状态的历史摘要。
    """
    from db.database import async_session
    from models.execution import Execution
    from sqlalchemy import select

    cutoff = datetime.utcnow() - timedelta(days=days)

    async with async_session() as session:
        result = await session.execute(
            select(Execution)
            .where(Execution.job_id == job_id)
            .where(Execution.created_at >= cutoff)
            .order_by(Execution.created_at.desc())
        )
        records = result.scalars().all()

    if not records:
        return f"Job '{job_id}' 在最近 {days} 天内没有执行记录。"

    succeeded = sum(1 for r in records if r.status == "succeeded")
    failed = sum(1 for r in records if r.status in ("failed", "alert"))
    total = len(records)

    lines = [f"Job '{job_id}' 近 {days} 天执行历史："]
    lines.append(f"  总次数: {total} | 成功: {succeeded} | 异常: {failed} | 成功率: {succeeded/total*100:.0f}%")
    lines.append("")
    lines.append("最近 10 次执行：")
    for r in records[:10]:
        time_str = r.created_at.strftime("%m-%d %H:%M") if r.created_at else "N/A"
        reason = f" — {r.alert_reason}" if r.alert_reason else ""
        lines.append(f"  [{r.status.upper():>9}] {time_str}{reason}")

    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════
# Tool 5: get_log_stats
# ═══════════════════════════════════════════════════════════════════
async def get_log_stats(exec_id: int) -> str:
    """获取指定执行记录日志的统计信息，帮助快速判断日志严重性。

    Args:
        exec_id: RunDeck 执行 ID

    Returns:
        日志统计：总行数、含 ERROR 行数、含 WARN 行数、含 Exception/Traceback 行数。
    """
    from services.rundeck_client import RundeckClient

    client = RundeckClient()
    try:
        log_text = await client.get_execution_log(exec_id)
    except Exception as e:
        return f"获取日志失败: {str(e)}"

    if not log_text:
        return "日志内容为空。"

    lines = log_text.split("\n")
    total = len(lines)
    errors = sum(1 for l in lines if re.search(r'\bERROR\b', l, re.IGNORECASE))
    warns = sum(1 for l in lines if re.search(r'\bWARN(?:ING)?\b', l, re.IGNORECASE))
    exceptions = sum(1 for l in lines if re.search(r'Exception|Traceback|FATAL', l, re.IGNORECASE))
    timeouts = sum(1 for l in lines if re.search(r'timeout|timed?\s*out', l, re.IGNORECASE))

    return (
        f"日志统计（执行 ID: {exec_id}）：\n"
        f"  总行数:     {total}\n"
        f"  ERROR 行:   {errors}\n"
        f"  WARN 行:    {warns}\n"
        f"  异常/堆栈:  {exceptions}\n"
        f"  超时相关:   {timeouts}\n"
        f"  ──────────────────\n"
        f"  严重性评估: {'🔴 高' if errors > 0 or exceptions > 0 else '🟡 中' if warns > 0 else '🟢 低'}"
    )
