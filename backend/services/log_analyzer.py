"""Log analysis engine – fingerprint matching for execution logs."""

import re
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models.execution import Fingerprint


class LogAnalyzer:
    """Analyzes RunDeck execution logs against stored fingerprint templates."""

    async def analyze(
        self,
        db: AsyncSession,
        job_id: str,
        log_text: str,
        rundeck_status: str,
    ) -> tuple[str, Optional[str]]:
        """
        Analyze a log against fingerprint templates.

        Returns:
            (status, alert_reason) where status is 'succeeded' / 'failed' / 'alert'
        """
        # 1. Check abnormal fingerprints first
        abnormal_fps = await self._get_fingerprints(db, job_id, "abnormal")
        for fp in abnormal_fps:
            if self._match_pattern(fp.pattern, log_text):
                return "alert", f"匹配异常指纹: {fp.description or fp.pattern}"

        # 2. If RunDeck itself reports failure, flag it
        if rundeck_status in ("failed", "aborted", "timedout"):
            return "failed", f"RunDeck 状态: {rundeck_status}"

        # 3. Check normal fingerprints – if none defined, trust RunDeck status
        normal_fps = await self._get_fingerprints(db, job_id, "normal")
        if normal_fps:
            matched = any(self._match_pattern(fp.pattern, log_text) for fp in normal_fps)
            if not matched:
                return "alert", "日志未匹配任何正常指纹模板"

        # 4. Default: RunDeck says succeeded → succeeded
        if rundeck_status == "succeeded":
            return "succeeded", None

        return "alert", f"未知状态: {rundeck_status}"

    async def _get_fingerprints(
        self, db: AsyncSession, job_id: str, pattern_type: str
    ) -> list[Fingerprint]:
        result = await db.execute(
            select(Fingerprint).where(
                Fingerprint.job_id == job_id,
                Fingerprint.pattern_type == pattern_type,
            )
        )
        return list(result.scalars().all())

    @staticmethod
    def _match_pattern(pattern: str, text: str) -> bool:
        """Match a pattern against log text. Supports regex and plain keyword."""
        try:
            return bool(re.search(pattern, text, re.MULTILINE | re.IGNORECASE))
        except re.error:
            # Fallback to plain substring match if pattern is invalid regex
            return pattern.lower() in text.lower()


log_analyzer = LogAnalyzer()
