"""
Module 11: Horizontal Scaling Worker Pool
Async task queue for parallel SAR generation.
"""
import asyncio
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from backend.case_loader import load_case_from_dict
from backend.rule_engine import run_alert_engine
from backend.case_builder import build_case
from backend.evidence_mapper import build_evidence_map, evidence_map_to_dict
from backend.sar_generator import generate_sar_narrative
from backend.audit_logger import log_event, AuditEvent


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class SARJob:
    job_id: str
    case_id: str
    case_data: Dict[str, Any]
    status: JobStatus = JobStatus.QUEUED
    result: Optional[Dict] = None
    error: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    user_id: Optional[int] = None


# ─── Global Job Registry ──────────────────────────────────────────────────────
_job_registry: Dict[str, SARJob] = {}
_job_queue: asyncio.Queue = None
_workers_started = False


def get_queue() -> asyncio.Queue:
    global _job_queue
    if _job_queue is None:
        _job_queue = asyncio.Queue()
    return _job_queue


async def process_single_sar(job: SARJob) -> Dict[str, Any]:
    """Process one SAR generation job end-to-end."""
    job.status = JobStatus.PROCESSING
    job.started_at = datetime.utcnow().isoformat()

    try:
        # Step 1: Load case
        case = load_case_from_dict(job.case_data)
        log_event(AuditEvent.CASE_LOADED, {"case_id": case.case_id}, case.case_id, job.user_id)

        # Step 2: Run alert engine
        alert_result = run_alert_engine(case)
        log_event(AuditEvent.ALERTS_TRIGGERED, {
            "alert_count": len(alert_result.alerts),
            "risk_score": alert_result.risk_score,
            "risk_level": alert_result.risk_level,
            "alerts": [a.alert_name for a in alert_result.alerts],
        }, case.case_id, job.user_id)

        # Step 3: Build investigation case
        investigation_case = build_case(case, alert_result)
        log_event(AuditEvent.CASE_BUILT, {
            "case_summary": investigation_case.case_summary[:200],
        }, case.case_id, job.user_id)

        # Step 4: Map evidence
        evidence_map = build_evidence_map(case, alert_result)
        log_event(AuditEvent.EVIDENCE_MAPPED, {
            "alert_count": len(evidence_map.evidence),
            "evidence_keys": list(evidence_map.evidence.keys()),
        }, case.case_id, job.user_id)

        # Step 5: Try RAG context
        rag_context = ""
        try:
            from rag.rag_engine import retrieve_context
            rag_context = retrieve_context(investigation_case.aml_typology + " " + " ".join(investigation_case.alert_names))
            log_event(AuditEvent.RAG_RETRIEVED, {
                "chunk_count": len(rag_context.split("\n\n")),
                "context_length": len(rag_context),
            }, case.case_id, job.user_id)
        except Exception:
            pass  # RAG is optional

        # Step 6: Generate SAR narrative
        sar_result = generate_sar_narrative(investigation_case, evidence_map, rag_context, job.user_id)
        log_event(AuditEvent.SAR_DRAFT_CREATED, {
            "narrative_length": len(sar_result["narrative"]),
        }, case.case_id, job.user_id)

        job.result = {
            "case_id": case.case_id,
            "narrative": sar_result["narrative"],
            "risk_score": alert_result.risk_score,
            "risk_level": alert_result.risk_level,
            "alerts": [a.alert_name for a in alert_result.alerts],
            "evidence_map": evidence_map_to_dict(evidence_map),
            "case_summary": investigation_case.case_summary,
            "generated_at": sar_result["generated_at"],
            "duration_ms": sar_result["duration_ms"],
        }
        job.status = JobStatus.COMPLETED

    except Exception as e:
        job.status = JobStatus.FAILED
        job.error = str(e)
        job.result = {"error": str(e)}

    job.completed_at = datetime.utcnow().isoformat()
    return job.result


async def worker(worker_id: int):
    """Async worker that processes jobs from the queue."""
    queue = get_queue()
    print(f"[Worker {worker_id}] Started")
    while True:
        job: SARJob = await queue.get()
        print(f"[Worker {worker_id}] Processing job {job.job_id} for case {job.case_id}")
        try:
            await process_single_sar(job)
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = str(e)
        finally:
            queue.task_done()
        print(f"[Worker {worker_id}] Completed job {job.job_id}: {job.status}")


async def start_workers(num_workers: int = 3):
    """Start the worker pool."""
    global _workers_started
    if not _workers_started:
        queue = get_queue()
        for i in range(num_workers):
            asyncio.create_task(worker(i + 1))
        _workers_started = True
        print(f"[WorkerPool] Started {num_workers} workers")


def submit_job(case_data: Dict[str, Any], user_id: Optional[int] = None) -> str:
    """Submit a SAR generation job to the queue. Returns job_id."""
    job_id = str(uuid.uuid4())
    case_id = case_data.get("case_id", job_id)

    job = SARJob(
        job_id=job_id,
        case_id=case_id,
        case_data=case_data,
        user_id=user_id,
    )
    _job_registry[job_id] = job

    # Schedule the job
    async def _enqueue():
        await get_queue().put(job)

    try:
        loop = asyncio.get_event_loop()
        loop.create_task(_enqueue())
    except RuntimeError:
        asyncio.run(_enqueue())

    log_event(AuditEvent.BATCH_JOB_STARTED, {
        "job_id": job_id,
        "case_id": case_id,
    }, case_id, user_id)

    return job_id


def get_job_status(job_id: str) -> Optional[Dict]:
    """Get the status of a submitted job."""
    job = _job_registry.get(job_id)
    if not job:
        return None
    return {
        "job_id": job.job_id,
        "case_id": job.case_id,
        "status": job.status,
        "created_at": job.created_at,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
        "result": job.result,
        "error": job.error,
    }


def get_all_jobs() -> List[Dict]:
    """Get status of all jobs."""
    return [get_job_status(jid) for jid in _job_registry]


async def run_batch_sync(cases: List[Dict[str, Any]], num_workers: int = 3) -> List[Dict]:
    """
    Run multiple SAR generations concurrently and return all results.
    Used for demo/testing.
    """
    tasks = [process_single_sar(SARJob(
        job_id=str(uuid.uuid4()),
        case_id=c.get("case_id", "unknown"),
        case_data=c,
    )) for c in cases]

    results = await asyncio.gather(*tasks, return_exceptions=True)
    return [r if not isinstance(r, Exception) else {"error": str(r)} for r in results]
