"""
Module 5: SAR Narrative Generator
Uses Ollama (Llama 3.1 8B) to generate regulator-ready SAR narratives.
"""
import os
import json
import httpx
from datetime import datetime
from typing import Dict, Any, Optional
from dotenv import load_dotenv

from backend.audit_logger import log_event, AuditEvent
from backend.evidence_mapper import get_evidence_summary

load_dotenv()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")


SAR_SYSTEM_PROMPT = """You are a senior Anti-Money Laundering (AML) Compliance Officer at a regulated financial institution in India. 
Your task is to write a formal Suspicious Activity Report (SAR) narrative that will be submitted to the Financial Intelligence Unit - India (FIU-IND).

CRITICAL INSTRUCTIONS:
1. Write in formal, regulatory language suitable for FIU-IND submission
2. Be factual and objective — only state what the evidence supports
3. Do NOT speculate beyond the evidence provided
4. Include specific transaction amounts, dates, and IDs where relevant
5. Structure the narrative with clear sections
6. Be unbiased — report facts, not assumptions about guilt
7. Use Indian financial terminology (₹, lakh, crore, NEFT, RTGS, etc.)
8. The narrative must be comprehensive yet concise (400-600 words)"""


def build_sar_prompt(investigation_case, evidence_map, rag_context: str = "") -> str:
    """Build the complete prompt for SAR generation."""
    ic = investigation_case
    em = evidence_map

    # Format transaction summary
    evidence_summary = get_evidence_summary(em)

    # Build transaction table
    all_txns = list(em.transaction_index.values())
    txn_lines = []
    for t in all_txns[:15]:  # Limit to 15 for prompt size
        txn_lines.append(
            f"  - {t['transaction_id']}: {t['date']} | ₹{t['amount']:,.0f} | "
            f"{t['type']} | {t['counterparty']} | {t['country']} | {t['narration']}"
        )
    txn_summary = "\n".join(txn_lines)

    rag_section = f"\n\nREGULATORY CONTEXT (from AML guidelines):\n{rag_context}" if rag_context else ""

    prompt = f"""CASE INFORMATION:
Case ID: {ic.case_id}
AML Typology: {ic.aml_typology}
Risk Level: {ic.risk_level.upper()}
Risk Score: (see alerts below)

SUBJECT INFORMATION:
Name: {ic.customer_name}
Customer ID: {ic.customer_id}
Account: {ic.account_number}

CASE SUMMARY:
{ic.case_summary}

SUSPICION REASONS:
{ic.suspicion_reason}

TRANSACTION PATTERN:
{ic.transaction_pattern}

TRANSACTION HISTORY (Period: {ic.date_range}):
{txn_summary}

ALERTS TRIGGERED WITH EVIDENCE:
{evidence_summary}
{rag_section}

TASK:
Generate a complete SAR narrative for FIU-IND submission. Structure it as follows:

1. SUBJECT IDENTIFICATION
2. ACCOUNT INFORMATION  
3. DESCRIPTION OF SUSPICIOUS ACTIVITY
4. TRANSACTION DETAILS
5. REASON FOR SUSPICION
6. SUPPORTING EVIDENCE
7. CONCLUSION AND REPORTING OBLIGATION

Begin the SAR narrative now:"""

    return prompt


def generate_sar_narrative(
    investigation_case,
    evidence_map,
    rag_context: str = "",
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Call Ollama to generate SAR narrative.
    Returns dict with narrative text and metadata.
    """
    prompt = build_sar_prompt(investigation_case, evidence_map, rag_context)
    full_prompt = f"{SAR_SYSTEM_PROMPT}\n\n{prompt}"

    # Log prompt to audit trail
    log_event(
        event_type=AuditEvent.PROMPT_SENT,
        payload={
            "prompt": full_prompt,
            "prompt_length": len(full_prompt),
            "model": OLLAMA_MODEL,
            "rag_context_length": len(rag_context),
        },
        case_id=investigation_case.case_id,
        user_id=user_id,
    )

    start_time = datetime.utcnow()

    try:
        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,    # Low temperature for factual output
                    "top_p": 0.9,
                    "num_predict": 1500,
                },
            },
            timeout=120.0,
        )
        response.raise_for_status()
        result = response.json()
        narrative = result.get("response", "").strip()

    except httpx.ConnectError:
        narrative = _generate_fallback_narrative(investigation_case, evidence_map)
        result = {"note": "Ollama not available — fallback template used"}

    except Exception as e:
        narrative = _generate_fallback_narrative(investigation_case, evidence_map)
        result = {"error": str(e), "note": "Fallback template used"}

    end_time = datetime.utcnow()
    duration_ms = int((end_time - start_time).total_seconds() * 1000)

    # Log LLM response to audit trail
    log_event(
        event_type=AuditEvent.LLM_RESPONSE,
        payload={
            "response": narrative,
            "response_length": len(narrative),
            "model": OLLAMA_MODEL,
            "duration_ms": duration_ms,
            "ollama_metadata": result,
        },
        case_id=investigation_case.case_id,
        user_id=user_id,
    )

    return {
        "narrative": narrative,
        "prompt_used": full_prompt,
        "model": OLLAMA_MODEL,
        "duration_ms": duration_ms,
        "generated_at": end_time.isoformat(),
    }


def _generate_fallback_narrative(investigation_case, evidence_map) -> str:
    """Fallback template-based SAR narrative when Ollama is unavailable."""
    ic = investigation_case
    em = evidence_map

    alerts_text = "\n".join([
        f"  • {name.replace('_', ' ').title()}: {entry.description}"
        for name, entry in em.evidence.items()
    ])

    all_txns = list(em.transaction_index.values())
    total_amount = sum(t["amount"] for t in all_txns)

    return f"""SUSPICIOUS ACTIVITY REPORT — FIU-IND SUBMISSION

1. SUBJECT IDENTIFICATION
Name: {ic.customer_name} | Customer ID: {ic.customer_id}
Account: {ic.account_number} | Period: {ic.date_range}

2. DESCRIPTION OF SUSPICIOUS ACTIVITY
This report is filed pursuant to the Prevention of Money Laundering Act (PMLA), 2002 and 
the Financial Intelligence Unit-India (FIU-IND) reporting obligations.

The subject account has exhibited transaction patterns consistent with {ic.aml_typology.replace('_', ' ')} 
activity during the period {ic.date_range}. Total transaction value under review: ₹{total_amount:,.0f}.

3. ALERTS TRIGGERED
{alerts_text}

4. TRANSACTION PATTERN
{ic.transaction_pattern}

5. REASON FOR SUSPICION
{ic.suspicion_reason}

6. CONCLUSION
Based on the above analysis, the transactions described herein are deemed suspicious and are 
being reported to FIU-IND in accordance with Rule 8 of the Prevention of Money Laundering 
(Maintenance of Records) Rules, 2005.

Risk Level: {ic.risk_level.upper()} | AML Typology: {ic.aml_typology}
Report Generated: {datetime.utcnow().strftime('%d-%m-%Y %H:%M UTC')}"""
