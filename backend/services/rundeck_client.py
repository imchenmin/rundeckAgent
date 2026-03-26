"""RunDeck API client – wraps key endpoints for projects, jobs, and executions."""

import httpx
from typing import Any, Optional
from config import settings


class RundeckClient:
    """Async HTTP client for RunDeck REST API."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_token: Optional[str] = None,
        api_version: Optional[int] = None,
    ):
        self.base_url = (base_url or settings.rundeck_url).rstrip("/")
        self.api_token = api_token or settings.rundeck_api_token
        self.api_version = api_version or settings.rundeck_api_version
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def _api_base(self) -> str:
        return f"{self.base_url}/api/{self.api_version}"

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "X-Rundeck-Auth-Token": self.api_token,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers=self._headers,
                timeout=30.0,
                proxy=None,
                trust_env=False,
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ─── Projects ────────────────────────────────────────────────────

    async def list_projects(self) -> list[dict[str, Any]]:
        """List all projects."""
        client = await self._get_client()
        resp = await client.get(f"{self._api_base}/projects")
        resp.raise_for_status()
        return resp.json()

    async def get_project(self, project: str) -> dict[str, Any]:
        """Get project info."""
        client = await self._get_client()
        resp = await client.get(f"{self._api_base}/project/{project}")
        resp.raise_for_status()
        return resp.json()

    # ─── Jobs ────────────────────────────────────────────────────────

    async def list_jobs(self, project: str) -> list[dict[str, Any]]:
        """List all jobs in a project."""
        client = await self._get_client()
        resp = await client.get(f"{self._api_base}/project/{project}/jobs")
        resp.raise_for_status()
        return resp.json()

    async def get_job(self, job_id: str) -> dict[str, Any]:
        """Get job metadata."""
        client = await self._get_client()
        resp = await client.get(f"{self._api_base}/job/{job_id}/info")
        resp.raise_for_status()
        return resp.json()

    # ─── Executions ──────────────────────────────────────────────────

    async def list_executions(
        self,
        project: str,
        job_id: Optional[str] = None,
        status: Optional[str] = None,
        max_results: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List executions for a project, optionally filtered by job or status."""
        params: dict[str, Any] = {"max": max_results, "offset": offset}
        if job_id:
            params["jobIdFilter"] = job_id
        if status:
            params["statusFilter"] = status
        client = await self._get_client()
        resp = await client.get(
            f"{self._api_base}/project/{project}/executions",
            params=params,
        )
        resp.raise_for_status()
        return resp.json()

    async def get_execution(self, exec_id: int) -> dict[str, Any]:
        """Get execution details by ID."""
        client = await self._get_client()
        resp = await client.get(f"{self._api_base}/execution/{exec_id}")
        resp.raise_for_status()
        return resp.json()

    async def get_execution_output(
        self, exec_id: int, offset: int = 0, max_lines: int = 5000
    ) -> dict[str, Any]:
        """Get execution log output."""
        client = await self._get_client()
        resp = await client.get(
            f"{self._api_base}/execution/{exec_id}/output",
            params={"offset": offset, "maxlines": max_lines, "format": "json"},
        )
        resp.raise_for_status()
        return resp.json()

    async def get_execution_output_text(self, exec_id: int) -> str:
        """Get execution log output as plain text – handy for fingerprint analysis."""
        data = await self.get_execution_output(exec_id)
        entries = data.get("entries", [])
        return "\n".join(entry.get("log", "") for entry in entries)

    # ─── Running Executions ──────────────────────────────────────────

    async def list_running_executions(self, project: str) -> dict[str, Any]:
        """List currently running executions in a project."""
        client = await self._get_client()
        resp = await client.get(
            f"{self._api_base}/project/{project}/executions/running"
        )
        resp.raise_for_status()
        return resp.json()


# Singleton instance
rundeck_client = RundeckClient()
