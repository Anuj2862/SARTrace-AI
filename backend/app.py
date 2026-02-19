"""
FastAPI Backend — Main Application
All routes for SAR generation, case management, audit trail, and auth.
"""
import os
import sys
import json
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, BackgroundTasks, Request
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from backend.db import get_db, get_db_session, Case as DBCase, SARReport, User, init_db
from backend.case_loader import load_case_from_dict
from backend.rule_engine import run_alert_engine
from backend.case_builder import build_case
from backend.evidence_mapper import build_evidence_map, evidence_map_to_dict
from backend.sar_generator import generate_sar_narrative
from backend.audit_logger import log_event, log_user_action, get_audit_trail, get_all_audit_logs, get_reasoning_chain, AuditEvent
from backend.report_generator import generate_html_report, save_html_report, generate_pdf_report
from backend.security import (
    authenticate_user, create_access_token, get_current_user,
    require_roles, mask_sensitive_fields, sanitize_sar_text, TokenData, Token
)
from backend.worker_pool import submit_job, get_job_status, get_all_jobs, run_batch_sync, start_workers

load_dotenv()

app = FastAPI(
    title="SAR Narrative Generator API",
    description="Explainable AI system for generating regulator-ready SAR narratives",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Initialize DB and start worker pool on startup."""
    try:
        init_db()
        print("[Startup] Database initialized")
    except Exception as e:
        print(f"[Startup] DB init warning: {e}")
    await start_workers(num_workers=3)
    print("[Startup] Worker pool started")


# ─── Pydantic Request/Response Models ─────────────────────────────────────────

class CaseUploadRequest(BaseModel):
    case_data: Dict[str, Any]


class SAREditRequest(BaseModel):
    edited_text: str
    edit_summary: Optional[str] = "Text modified by analyst"


class RefinementRequest(BaseModel):
    instruction: str          # e.g. "Add more detail about structuring behaviour"
    current_text: Optional[str] = None  # If provided, use this instead of DB version


class ReviewRequest(BaseModel):
    comments: Optional[str] = ""


class BatchRequest(BaseModel):
    cases: List[Dict[str, Any]]


# ─── Auth Routes ──────────────────────────────────────────────────────────────

@app.post("/auth/login", response_model=Token, tags=["Auth"])
async def login(form_data: OAuth2PasswordRequestForm = Depends(), request: Request = None):
    """Authenticate user and return JWT token."""
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    token = create_access_token({"sub": user.username, "role": user.role, "user_id": user.id})

    log_event(AuditEvent.USER_LOGIN, {
        "username": user.username,
        "role": user.role,
    }, user_id=user.id)

    log_user_action(user.id, "login", details={"role": user.role})

    return Token(access_token=token, token_type="bearer", role=user.role, full_name=user.full_name or user.username)


@app.get("/auth/me", tags=["Auth"])
async def get_me(current_user: TokenData = Depends(get_current_user)):
    return {"username": current_user.username, "role": current_user.role, "user_id": current_user.user_id}


# ─── Case Routes ──────────────────────────────────────────────────────────────

@app.post("/cases/upload", tags=["Cases"])
async def upload_case(
    payload: CaseUploadRequest,
    current_user: TokenData = Depends(require_roles(["analyst", "admin"])),
):
    """Upload a case and run the full SAR generation pipeline."""
    case_data = payload.case_data
    case_id = case_data.get("case_id", f"CASE_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}")

    db = get_db_session()
    try:
        # Check if case already exists
        existing = db.query(DBCase).filter(DBCase.case_id == case_id).first()
        if existing:
            raise HTTPException(status_code=409, detail=f"Case {case_id} already exists")

        # Step 1: Load case
        case = load_case_from_dict(case_data)
        log_event(AuditEvent.CASE_LOADED, {"case_id": case_id, "customer": case.customer_profile.name},
                  case_id, current_user.user_id)

        # Step 2: Run alert engine
        alert_result = run_alert_engine(case)
        log_event(AuditEvent.ALERTS_TRIGGERED, {
            "alert_count": len(alert_result.alerts),
            "risk_score": alert_result.risk_score,
            "risk_level": alert_result.risk_level,
            "alerts": [{"name": a.alert_name, "severity": a.severity} for a in alert_result.alerts],
        }, case_id, current_user.user_id)

        # Step 3: Build investigation case
        investigation_case = build_case(case, alert_result)
        log_event(AuditEvent.CASE_BUILT, {"case_summary": investigation_case.case_summary[:300]},
                  case_id, current_user.user_id)

        # Step 4: Map evidence
        evidence_map = build_evidence_map(case, alert_result)
        em_dict = evidence_map_to_dict(evidence_map)
        log_event(AuditEvent.EVIDENCE_MAPPED, {
            "alert_count": len(evidence_map.evidence),
            "evidence_keys": list(evidence_map.evidence.keys()),
        }, case_id, current_user.user_id)

        # Step 5: RAG context
        rag_context = ""
        try:
            from rag.rag_engine import retrieve_context
            rag_context = retrieve_context(investigation_case.aml_typology + " " + " ".join(investigation_case.alert_names))
            log_event(AuditEvent.RAG_RETRIEVED, {"context_length": len(rag_context)}, case_id, current_user.user_id)
        except Exception:
            pass

        # Step 6: Generate SAR narrative
        sar_result = generate_sar_narrative(investigation_case, evidence_map, rag_context, current_user.user_id)
        narrative = sanitize_sar_text(sar_result["narrative"])

        # Step 7: Generate HTML report
        html_report = generate_html_report(case_id, narrative, investigation_case, evidence_map)
        html_path = save_html_report(html_report, case_id)

        # Step 8: Save to DB
        db_case = DBCase(
            case_id=case_id,
            raw_data=case_data,
            alerts_triggered=[{"name": a.alert_name, "severity": a.severity, "description": a.description} for a in alert_result.alerts],
            risk_score=alert_result.risk_score,
            case_summary={"summary": investigation_case.case_summary, "risk_level": alert_result.risk_level},
            evidence_map=em_dict,
            status="draft",
            created_by=current_user.user_id,
        )
        db.add(db_case)

        sar_report = SARReport(
            case_id=case_id,
            version=1,
            draft_text=narrative,
            final_text=narrative,
            html_report=html_report,
            pdf_path=html_path,
            status="draft",
            created_by=current_user.user_id,
        )
        db.add(sar_report)
        db.commit()

        log_event(AuditEvent.SAR_DRAFT_CREATED, {"narrative_length": len(narrative)}, case_id, current_user.user_id)
        log_user_action(current_user.user_id, "upload_case", "case", case_id)

        return {
            "case_id": case_id,
            "status": "draft",
            "risk_score": alert_result.risk_score,
            "risk_level": alert_result.risk_level,
            "alerts_count": len(alert_result.alerts),
            "alerts": [a.alert_name for a in alert_result.alerts],
            "narrative_preview": narrative[:300] + "...",
            "message": "SAR draft generated successfully",
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@app.get("/cases", tags=["Cases"])
async def list_cases(current_user: TokenData = Depends(get_current_user)):
    """List all cases."""
    db = get_db_session()
    try:
        cases = db.query(DBCase).order_by(DBCase.created_at.desc()).all()
        return [
            {
                "case_id": c.case_id,
                "status": c.status,
                "risk_score": c.risk_score,
                "risk_level": (c.case_summary or {}).get("risk_level", "unknown"),
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "customer_name": (c.raw_data or {}).get("customer_profile", {}).get("name", "Unknown"),
            }
            for c in cases
        ]
    finally:
        db.close()


@app.get("/cases/{case_id}", tags=["Cases"])
async def get_case(case_id: str, current_user: TokenData = Depends(get_current_user)):
    """Get case details with masked sensitive fields based on role."""
    db = get_db_session()
    try:
        case = db.query(DBCase).filter(DBCase.case_id == case_id).first()
        if not case:
            raise HTTPException(status_code=404, detail="Case not found")

        masked_data = mask_sensitive_fields(case.raw_data or {}, current_user.role)
        return {
            "case_id": case.case_id,
            "status": case.status,
            "risk_score": case.risk_score,
            "case_summary": case.case_summary,
            "alerts_triggered": case.alerts_triggered,
            "evidence_map": case.evidence_map,
            "raw_data": masked_data,
            "created_at": case.created_at.isoformat() if case.created_at else None,
        }
    finally:
        db.close()


@app.get("/cases/{case_id}/sar", tags=["SAR"])
async def get_sar(case_id: str, current_user: TokenData = Depends(get_current_user)):
    """Get the SAR report for a case."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).order_by(SARReport.version.desc()).first()
        if not sar:
            raise HTTPException(status_code=404, detail="SAR not found")
        return {
            "case_id": case_id,
            "version": sar.version,
            "draft_text": sar.draft_text,
            "final_text": sar.final_text,
            "status": sar.status,
            "reviewer_comments": sar.reviewer_comments,
            "created_at": sar.created_at.isoformat() if sar.created_at else None,
            "updated_at": sar.updated_at.isoformat() if sar.updated_at else None,
        }
    finally:
        db.close()


@app.put("/cases/{case_id}/sar", tags=["SAR"])
async def edit_sar(
    case_id: str,
    payload: SAREditRequest,
    current_user: TokenData = Depends(require_roles(["analyst", "admin"])),
):
    """Edit SAR draft text (analyst only)."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).order_by(SARReport.version.desc()).first()
        if not sar:
            raise HTTPException(status_code=404, detail="SAR not found")

        old_text = sar.final_text
        sar.final_text = sanitize_sar_text(payload.edited_text)
        sar.updated_at = datetime.utcnow()
        db.commit()

        log_event(AuditEvent.USER_EDIT, {
            "edit_summary": payload.edit_summary,
            "old_length": len(old_text or ""),
            "new_length": len(payload.edited_text),
            "diff_chars": len(payload.edited_text) - len(old_text or ""),
        }, case_id, current_user.user_id)
        log_user_action(current_user.user_id, "edit_sar", "sar_report", case_id, {"edit_summary": payload.edit_summary})

        return {"message": "SAR updated successfully", "case_id": case_id}
    finally:
        db.close()


@app.post("/cases/{case_id}/sar/refine", tags=["SAR"])
async def refine_sar(
    case_id: str,
    payload: RefinementRequest,
    current_user: TokenData = Depends(require_roles(["analyst", "admin"])),
):
    """Refine the SAR narrative using a user-supplied instruction via the LLM."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).order_by(SARReport.version.desc()).first()
        if not sar:
            raise HTTPException(status_code=404, detail="SAR not found")

        # Use the text passed from the UI (may include unsaved edits) or fall back to DB
        base_text = payload.current_text or sar.final_text or sar.draft_text or ""

        refinement_prompt = f"""You are a senior AML Compliance Officer. You have been given an existing SAR (Suspicious Activity Report) narrative and a specific instruction to improve it.

EXISTING SAR NARRATIVE:
\"\"\"
{base_text}
\"\"\"

ANALYST INSTRUCTION:
{payload.instruction}

TASK:
Rewrite the entire SAR narrative incorporating the analyst's instruction above.
- Keep the formal, regulatory tone suitable for FIU-IND submission
- Preserve all factual transaction details, amounts, and IDs
- Apply the requested changes throughout the narrative
- Keep the same structure (numbered sections) unless the instruction says otherwise
- Output ONLY the revised narrative — no explanations or meta-commentary

REVISED SAR NARRATIVE:"""

        # Log the refinement request
        log_event(AuditEvent.PROMPT_SENT, {
            "type": "refinement",
            "instruction": payload.instruction,
            "prompt": refinement_prompt,
            "prompt_length": len(refinement_prompt),
            "model": os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
        }, case_id, current_user.user_id)

        # Call Ollama
        try:
            ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            ollama_model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
            import httpx as _httpx
            response = _httpx.post(
                f"{ollama_url}/api/generate",
                json={
                    "model": ollama_model,
                    "prompt": refinement_prompt,
                    "stream": False,
                    "options": {"temperature": 0.4, "top_p": 0.9, "num_predict": 1800},
                },
                timeout=180.0,
            )
            response.raise_for_status()
            refined_text = response.json().get("response", "").strip()
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"LLM unavailable: {str(e)}. Ensure Ollama is running with llama3.1:8b pulled.")

        log_event(AuditEvent.LLM_RESPONSE, {
            "type": "refinement",
            "instruction": payload.instruction,
            "response": refined_text,
            "response_length": len(refined_text),
        }, case_id, current_user.user_id)

        return {
            "case_id": case_id,
            "refined_text": refined_text,
            "instruction_used": payload.instruction,
            "message": "Narrative refined successfully. Review and save when ready.",
        }
    finally:
        db.close()



@app.post("/cases/{case_id}/submit", tags=["SAR"])
async def submit_sar(
    case_id: str,
    current_user: TokenData = Depends(require_roles(["analyst", "admin"])),
):
    """Submit SAR for manager review."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).first()
        case = db.query(DBCase).filter(DBCase.case_id == case_id).first()
        if not sar or not case:
            raise HTTPException(status_code=404, detail="Case/SAR not found")

        sar.status = "submitted"
        case.status = "under_review"
        db.commit()

        log_event(AuditEvent.SAR_SUBMITTED, {}, case_id, current_user.user_id)
        log_user_action(current_user.user_id, "submit_sar", "sar_report", case_id)
        return {"message": "SAR submitted for review", "case_id": case_id}
    finally:
        db.close()


@app.post("/cases/{case_id}/approve", tags=["SAR"])
async def approve_sar(
    case_id: str,
    payload: ReviewRequest,
    current_user: TokenData = Depends(require_roles(["manager", "admin"])),
):
    """Approve SAR (manager only)."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).first()
        case = db.query(DBCase).filter(DBCase.case_id == case_id).first()
        if not sar or not case:
            raise HTTPException(status_code=404, detail="Not found")

        sar.status = "approved"
        sar.reviewer_comments = payload.comments
        sar.reviewed_by = current_user.user_id
        case.status = "approved"
        db.commit()

        log_event(AuditEvent.SAR_APPROVED, {"comments": payload.comments}, case_id, current_user.user_id)
        log_user_action(current_user.user_id, "approve_sar", "sar_report", case_id, {"comments": payload.comments})
        return {"message": "SAR approved", "case_id": case_id}
    finally:
        db.close()


@app.post("/cases/{case_id}/reject", tags=["SAR"])
async def reject_sar(
    case_id: str,
    payload: ReviewRequest,
    current_user: TokenData = Depends(require_roles(["manager", "admin"])),
):
    """Reject SAR (manager only)."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).first()
        case = db.query(DBCase).filter(DBCase.case_id == case_id).first()
        if not sar or not case:
            raise HTTPException(status_code=404, detail="Not found")

        sar.status = "rejected"
        sar.reviewer_comments = payload.comments
        sar.reviewed_by = current_user.user_id
        case.status = "rejected"
        db.commit()

        log_event(AuditEvent.SAR_REJECTED, {"comments": payload.comments}, case_id, current_user.user_id)
        log_user_action(current_user.user_id, "reject_sar", "sar_report", case_id, {"comments": payload.comments})
        return {"message": "SAR rejected", "case_id": case_id}
    finally:
        db.close()


# ─── Report Routes ────────────────────────────────────────────────────────────

@app.get("/cases/{case_id}/report", response_class=HTMLResponse, tags=["Reports"])
async def get_html_report(case_id: str, current_user: TokenData = Depends(get_current_user)):
    """Get the clickable HTML SAR report."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).first()
        if not sar or not sar.html_report:
            raise HTTPException(status_code=404, detail="Report not found")
        return HTMLResponse(content=sar.html_report)
    finally:
        db.close()


@app.get("/cases/{case_id}/report/pdf", tags=["Reports"])
async def get_pdf_report(case_id: str, current_user: TokenData = Depends(get_current_user)):
    """Download the PDF SAR report."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).first()
        if not sar:
            raise HTTPException(status_code=404, detail="SAR not found")

        if sar.pdf_path and os.path.exists(sar.pdf_path) and sar.pdf_path.endswith(".pdf"):
            return FileResponse(sar.pdf_path, media_type="application/pdf", filename=f"SAR_{case_id}.pdf")

        # Generate PDF on demand
        if sar.html_report:
            pdf_path = generate_pdf_report(sar.html_report, case_id)
            if pdf_path:
                return FileResponse(pdf_path, media_type="application/pdf", filename=f"SAR_{case_id}.pdf")

        raise HTTPException(status_code=503, detail="PDF generation unavailable (WeasyPrint not installed)")
    finally:
        db.close()


@app.get("/cases/{case_id}/report/download", response_class=HTMLResponse, tags=["Reports"])
async def get_printable_report(case_id: str, current_user: TokenData = Depends(get_current_user)):
    """Get a print-optimised HTML report for browser Save-as-PDF."""
    db = get_db_session()
    try:
        sar = db.query(SARReport).filter(SARReport.case_id == case_id).first()
        if not sar or not sar.html_report:
            raise HTTPException(status_code=404, detail="Report not found")

        # Inject a print-friendly override: white background, no modal JS noise
        print_style = """
<style>
  @media print {
    .modal-overlay { display: none !important; }
    body { background: white !important; }
    .container { box-shadow: none !important; margin: 0 !important; }
    a.evidence-link { color: #0f3460 !important; text-decoration: none !important; border: 1px solid #0f3460 !important; }
  }
</style>
<script>window.onload = function(){ window.print(); }</script>
"""
        html = sar.html_report.replace("</head>", print_style + "</head>")
        return HTMLResponse(content=html)
    finally:
        db.close()


# ─── Audit Routes ─────────────────────────────────────────────────────────────

@app.get("/cases/{case_id}/audit", tags=["Audit"])
async def get_case_audit(
    case_id: str,
    current_user: TokenData = Depends(require_roles(["auditor", "manager", "admin"])),
):
    """Get full audit trail for a case."""
    trail = get_audit_trail(case_id)
    log_user_action(current_user.user_id, "view_audit_trail", "case", case_id)
    return {"case_id": case_id, "audit_trail": trail, "total_events": len(trail)}


@app.get("/cases/{case_id}/reasoning", tags=["Audit"])
async def get_reasoning(
    case_id: str,
    current_user: TokenData = Depends(require_roles(["auditor", "manager", "admin"])),
):
    """Get structured reasoning chain — why the AI wrote what it wrote."""
    chain = get_reasoning_chain(case_id)
    return chain


@app.get("/audit/logs", tags=["Audit"])
async def get_all_logs(
    limit: int = 100,
    offset: int = 0,
    current_user: TokenData = Depends(require_roles(["auditor", "admin"])),
):
    """Get all audit logs (auditor only)."""
    logs = get_all_audit_logs(limit=limit, offset=offset)
    return {"logs": logs, "count": len(logs)}


# ─── Batch / Worker Pool Routes ───────────────────────────────────────────────

@app.post("/batch/generate", tags=["Batch"])
async def batch_generate(
    payload: BatchRequest,
    current_user: TokenData = Depends(require_roles(["analyst", "admin"])),
):
    """Submit multiple cases for parallel SAR generation."""
    if len(payload.cases) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 cases per batch")

    job_ids = []
    for case_data in payload.cases:
        job_id = submit_job(case_data, current_user.user_id)
        job_ids.append({"case_id": case_data.get("case_id"), "job_id": job_id})

    return {"submitted": len(job_ids), "jobs": job_ids, "message": "Jobs queued for parallel processing"}


@app.post("/batch/generate-sync", tags=["Batch"])
async def batch_generate_sync(
    payload: BatchRequest,
    current_user: TokenData = Depends(require_roles(["analyst", "admin"])),
):
    """Generate multiple SARs synchronously (for demo)."""
    if len(payload.cases) > 5:
        raise HTTPException(status_code=400, detail="Maximum 5 cases for sync batch")

    results = await run_batch_sync(payload.cases)
    return {"processed": len(results), "results": results}


@app.get("/batch/jobs", tags=["Batch"])
async def list_jobs(current_user: TokenData = Depends(get_current_user)):
    """List all batch jobs."""
    return {"jobs": get_all_jobs()}


@app.get("/batch/jobs/{job_id}", tags=["Batch"])
async def get_job(job_id: str, current_user: TokenData = Depends(get_current_user)):
    """Get status of a specific batch job."""
    status = get_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="Job not found")
    return status


# ─── Health Check ─────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health():
    """Health check endpoint."""
    from rag.rag_engine import get_collection_count
    try:
        rag_docs = get_collection_count()
    except Exception:
        rag_docs = -1

    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "rag_documents": rag_docs,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app:app", host="0.0.0.0", port=8080, reload=True)
