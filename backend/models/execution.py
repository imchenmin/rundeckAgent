"""SQLAlchemy database models."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, Index
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Execution(Base):
    """RunDeck job execution record."""

    __tablename__ = "executions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rundeck_exec_id = Column(Integer, unique=True, nullable=False, index=True)
    project = Column(String(128), nullable=False)
    job_name = Column(String(256), nullable=False)
    job_id = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False)  # succeeded / failed / alert
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    log_summary = Column(Text, nullable=True)
    alert_reason = Column(Text, nullable=True)
    operator = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_executions_project_status", "project", "status"),
        Index("ix_executions_created_at", "created_at"),
    )


class Fingerprint(Base):
    """Log fingerprint template for a job."""

    __tablename__ = "fingerprints"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(64), nullable=False, index=True)
    job_name = Column(String(256), nullable=True)
    pattern_type = Column(String(16), nullable=False)  # normal / abnormal
    pattern = Column(Text, nullable=False)  # regex or keyword pattern
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
