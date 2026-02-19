"""
Module 7: Audit Trail Engine (MOST IMPORTANT)
Logs every system action to PostgreSQL with full payload.
Answers: "Why did the AI write what it wrote?"
"""
import json
from datetime import datetime
from typing import Any, Dict, Optional
from backend.db import get_db_session, AuditLog, UserAction


# ─── Event Types ──────────────────────────────────────────────────────────────
class AuditEvent:
    CASE_LOADED = "case_loaded"
    ALERTS_TRIGGERED = "alerts_triggered"
    CASE_BUILT = "case_built"
    EVIDENCE_MAPPED = "evidence_mapped"
    RAG_RETRIEVED = "rag_retrieved"
    PROMPT_SENT = "prompt_sent"
    LLM_RESPONSE = "llm_response"
    SAR_DRAFT_CREATED = "sar_draft_created"
    USER_EDIT = "user_edit"
    SAR_SUBMITTED = "sar_submitted"
    SAR_APPROVED = "sar_approved"
    SAR_REJECTED = "sar_rejected"
    REPORT_GENERATED = "report_generated"
    USER_LOGIN = "user_login"
    USER_LOGOUT = "user_logout"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    BATCH_JOB_STARTED = "batch_job_started"
    BATCH_JOB_COMPLETED = "batch_job_completed"


def log_event(
    event_type: str,
    payload: Dict[str, Any],
    case_id: Optional[str] = None,
    user_id: Optional[int] = None,
    ip_address: Optional[str] = None,
) -> int:
    """
    Log an audit event to PostgreSQL.
    Returns the ID of the created log entry.
    """
    db = get_db_session()
    try:
        entry = AuditLog(
            case_id=case_id,
            event_type=event_type,
            event_payload=payload,
            user_id=user_id,
            ip_address=ip_address,
            timestamp=datetime.utcnow(),
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry.id
    except Exception as e:
        db.rollback()
        print(f"[AUDIT ERROR] Failed to log event {event_type}: {e}")
        return -1
    finally:
        db.close()


def log_user_action(
    user_id: int,
    action: str,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    details: Optional[Dict] = None,
) -> None:
    """Log a user action to the user_actions table."""
    db = get_db_session()
    try:
        entry = UserAction(
            user_id=user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or {},
            timestamp=datetime.utcnow(),
        )
        db.add(entry)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[AUDIT ERROR] Failed to log user action {action}: {e}")
    finally:
        db.close()


def get_audit_trail(case_id: str) -> list:
    """Retrieve full audit trail for a case, ordered by timestamp."""
    db = get_db_session()
    try:
        logs = (
            db.query(AuditLog)
            .filter(AuditLog.case_id == case_id)
            .order_by(AuditLog.timestamp.asc())
            .all()
        )
        return [
            {
                "id": log.id,
                "event_type": log.event_type,
                "payload": log.event_payload,
                "user_id": log.user_id,
                "ip_address": log.ip_address,
                "timestamp": log.timestamp.isoformat() if log.timestamp else None,
            }
            for log in logs
        ]
    finally:
        db.close()


def get_all_audit_logs(limit: int = 200, offset: int = 0) -> list:
    """Retrieve all audit logs (for auditor dashboard)."""
    db = get_db_session()
    try:
        logs = (
            db.query(AuditLog)
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
            .offset(offset)
            .all()
        )
        return [
            {
                "id": log.id,
                "case_id": log.case_id,
                "event_type": log.event_type,
                "payload": log.event_payload,
                "user_id": log.user_id,
                "timestamp": log.timestamp.isoformat() if log.timestamp else None,
            }
            for log in logs
        ]
    finally:
        db.close()


def get_reasoning_chain(case_id: str) -> Dict[str, Any]:
    """
    Build a structured reasoning chain for a case.
    Shows: input → alerts → evidence → prompt → LLM output → edits → approval.
    """
    trail = get_audit_trail(case_id)
    chain = {
        "case_id": case_id,
        "steps": [],
        "prompt_used": None,
        "llm_output": None,
        "user_edits": [],
        "final_decision": None,
    }

    for log in trail:
        step = {
            "step": log["event_type"],
            "timestamp": log["timestamp"],
            "summary": _summarize_event(log["event_type"], log["payload"]),
        }
        chain["steps"].append(step)

        if log["event_type"] == AuditEvent.PROMPT_SENT:
            chain["prompt_used"] = log["payload"].get("prompt", "")
        elif log["event_type"] == AuditEvent.LLM_RESPONSE:
            chain["llm_output"] = log["payload"].get("response", "")
        elif log["event_type"] == AuditEvent.USER_EDIT:
            chain["user_edits"].append(log["payload"])
        elif log["event_type"] in (AuditEvent.SAR_APPROVED, AuditEvent.SAR_REJECTED):
            chain["final_decision"] = {
                "decision": log["event_type"],
                "timestamp": log["timestamp"],
                "comments": log["payload"].get("comments", ""),
            }

    return chain


def _summarize_event(event_type: str, payload: Dict) -> str:
    summaries = {
        AuditEvent.CASE_LOADED: "Case data loaded and validated",
        AuditEvent.ALERTS_TRIGGERED: f"Alerts triggered: {payload.get('alert_count', 0)}, Risk score: {payload.get('risk_score', 0)}",
        AuditEvent.CASE_BUILT: "Investigation case structure built",
        AuditEvent.EVIDENCE_MAPPED: f"Evidence mapped for {payload.get('alert_count', 0)} alerts",
        AuditEvent.RAG_RETRIEVED: f"Retrieved {payload.get('chunk_count', 0)} regulatory context chunks",
        AuditEvent.PROMPT_SENT: f"Prompt sent to LLM ({payload.get('prompt_length', 0)} chars)",
        AuditEvent.LLM_RESPONSE: f"LLM generated SAR narrative ({payload.get('response_length', 0)} chars)",
        AuditEvent.SAR_DRAFT_CREATED: "SAR draft created and saved",
        AuditEvent.USER_EDIT: f"User edited SAR: {payload.get('edit_summary', 'text modified')}",
        AuditEvent.SAR_SUBMITTED: "SAR submitted for manager review",
        AuditEvent.SAR_APPROVED: f"SAR approved. Comments: {payload.get('comments', 'None')}",
        AuditEvent.SAR_REJECTED: f"SAR rejected. Reason: {payload.get('comments', 'None')}",
        AuditEvent.REPORT_GENERATED: "HTML/PDF report generated with clickable evidence links",
    }
    return summaries.get(event_type, f"Event: {event_type}")
