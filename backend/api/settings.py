"""Settings API – manage RunDeck connection, alert channels, fingerprints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from models.execution import Fingerprint
from services.rundeck_client import rundeck_client

router = APIRouter(prefix="/api/settings", tags=["settings"])


# ─── Fingerprint CRUD ─────────────────────────────────────────────


class FingerprintCreate(BaseModel):
    job_id: str
    job_name: Optional[str] = None
    pattern_type: str  # normal / abnormal
    pattern: str  # regex or keyword
    description: Optional[str] = None


class FingerprintResponse(BaseModel):
    id: int
    job_id: str
    job_name: Optional[str] = None
    pattern_type: str
    pattern: str
    description: Optional[str] = None

    class Config:
        from_attributes = True


@router.get("/fingerprints", response_model=list[FingerprintResponse])
async def list_fingerprints(
    job_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """List all fingerprint templates, optionally filtered by job_id."""
    query = select(Fingerprint)
    if job_id:
        query = query.where(Fingerprint.job_id == job_id)
    result = await db.execute(query.order_by(Fingerprint.created_at.desc()))
    return list(result.scalars().all())


@router.post("/fingerprints", response_model=FingerprintResponse)
async def create_fingerprint(
    fp: FingerprintCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new fingerprint template."""
    fingerprint = Fingerprint(
        job_id=fp.job_id,
        job_name=fp.job_name,
        pattern_type=fp.pattern_type,
        pattern=fp.pattern,
        description=fp.description,
    )
    db.add(fingerprint)
    await db.commit()
    await db.refresh(fingerprint)
    return fingerprint


@router.delete("/fingerprints/{fp_id}")
async def delete_fingerprint(fp_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a fingerprint template by ID."""
    result = await db.execute(select(Fingerprint).where(Fingerprint.id == fp_id))
    fp = result.scalar_one_or_none()
    if not fp:
        raise HTTPException(status_code=404, detail="Fingerprint not found")
    await db.delete(fp)
    await db.commit()
    return {"status": "deleted", "id": fp_id}


# ─── Connection Test ───────────────────────────────────────────────


@router.get("/test-connection")
async def test_rundeck_connection():
    """Test connectivity to RunDeck API."""
    try:
        projects = await rundeck_client.list_projects()
        return {
            "status": "ok",
            "project_count": len(projects),
            "projects": [p.get("name") for p in projects],
        }
    except Exception as e:
        return {"status": "error", "detail": str(e)}
