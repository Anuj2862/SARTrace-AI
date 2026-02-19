"""
Database connection and ORM models for SAR system.
"""
import os
from datetime import datetime
from typing import Optional
from sqlalchemy import create_engine, Column, Integer, String, Text, Boolean, DateTime, JSON, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://sar_user:sar_password@localhost:5432/sar_db")

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ─── ORM Models ──────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)
    full_name = Column(String(200))
    email = Column(String(200))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Case(Base):
    __tablename__ = "cases"
    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(String(100), unique=True, nullable=False)
    raw_data = Column(JSON, nullable=False)
    alerts_triggered = Column(JSON)
    risk_score = Column(Integer, default=0)
    case_summary = Column(JSON)
    evidence_map = Column(JSON)
    status = Column(String(50), default="new")
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SARReport(Base):
    __tablename__ = "sar_reports"
    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(String(100), ForeignKey("cases.case_id"), nullable=False)
    version = Column(Integer, default=1)
    draft_text = Column(Text)
    final_text = Column(Text)
    html_report = Column(Text)
    pdf_path = Column(String(500))
    status = Column(String(50), default="draft")
    reviewer_comments = Column(Text)
    created_by = Column(Integer, ForeignKey("users.id"))
    reviewed_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(String(100))
    event_type = Column(String(100), nullable=False)
    event_payload = Column(JSON)
    user_id = Column(Integer, ForeignKey("users.id"))
    ip_address = Column(String(50))
    timestamp = Column(DateTime, default=datetime.utcnow)


class UserAction(Base):
    __tablename__ = "user_actions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String(200), nullable=False)
    target_type = Column(String(100))
    target_id = Column(String(200))
    details = Column(JSON)
    timestamp = Column(DateTime, default=datetime.utcnow)


# ─── DB Helpers ───────────────────────────────────────────────────────────────

def get_db():
    """FastAPI dependency: yields a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_session() -> Session:
    """Direct session for non-FastAPI use."""
    return SessionLocal()


def init_db():
    """Create all tables (fallback if schema.sql not used)."""
    Base.metadata.create_all(bind=engine)
