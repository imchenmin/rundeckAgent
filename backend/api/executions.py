"""Execution record query APIs for the frontend dashboard."""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from models.execution import Execution
from services.rundeck_client import rundeck_client

router = APIRouter(prefix="/api/executions", tags=["executions"])


class ExecutionResponse(BaseModel):
    id: int
    rundeck_exec_id: int
    project: str
    job_name: str
    job_id: str
    status: str
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    log_summary: Optional[str] = None
    alert_reason: Optional[str] = None
    operator: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PaginatedExecutions(BaseModel):
    total: int
    items: list[ExecutionResponse]


class DashboardStats(BaseModel):
    total_today: int
    succeeded_today: int
    failed_today: int
    alert_count: int


@router.get("/", response_model=PaginatedExecutions)
async def list_executions(
    project: Optional[str] = None,
    status: Optional[str] = None,
    days: int = Query(default=1, ge=1, le=30),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """List execution records with optional filters."""
    since = datetime.now() - timedelta(days=days)
    conditions = [Execution.created_at >= since]

    if project:
        conditions.append(Execution.project == project)
    if status:
        conditions.append(Execution.status == status)

    # Total count
    total = await db.scalar(
        select(func.count(Execution.id)).where(and_(*conditions))
    )

    # Items
    result = await db.execute(
        select(Execution)
        .where(and_(*conditions))
        .order_by(desc(Execution.created_at))
        .offset(offset)
        .limit(limit)
    )
    items = result.scalars().all()

    return PaginatedExecutions(total=total or 0, items=items)


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
):
    """Get dashboard summary stats for today."""
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    total = await db.scalar(
        select(func.count(Execution.id)).where(Execution.created_at >= today_start)
    ) or 0

    succeeded = await db.scalar(
        select(func.count(Execution.id)).where(
            and_(Execution.created_at >= today_start, Execution.status == "succeeded")
        )
    ) or 0

    failed = await db.scalar(
        select(func.count(Execution.id)).where(
            and_(
                Execution.created_at >= today_start,
                Execution.status == "failed",
            )
        )
    ) or 0

    alerts = await db.scalar(
        select(func.count(Execution.id)).where(
            and_(
                Execution.created_at >= today_start,
                Execution.status == "alert",
            )
        )
    ) or 0

    return DashboardStats(
        total_today=total,
        succeeded_today=succeeded,
        failed_today=failed,
        alert_count=alerts,
    )


@router.get("/{exec_id}", response_model=ExecutionResponse)
async def get_execution(
    exec_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a single execution record."""
    result = await db.execute(
        select(Execution).where(Execution.id == exec_id)
    )
    execution = result.scalar_one_or_none()
    if not execution:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Execution not found")
    return execution


@router.get("/{exec_id}/log")
async def get_execution_log(exec_id: int, db: AsyncSession = Depends(get_db)):
    """Fetch full log from RunDeck for a given execution record."""
    result = await db.execute(
        select(Execution).where(Execution.id == exec_id)
    )
    execution = result.scalar_one_or_none()
    if not execution:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Execution not found")

    log_text = await rundeck_client.get_execution_output_text(execution.rundeck_exec_id)
    return {"exec_id": exec_id, "rundeck_exec_id": execution.rundeck_exec_id, "log": log_text}


@router.get("/projects/list")
async def list_rundeck_projects():
    """List projects from RunDeck (proxy)."""
    projects = await rundeck_client.list_projects()
    return [{"name": p.get("name"), "description": p.get("description", "")} for p in projects]
