"""
Module 4: Evidence Mapping Engine (CRITICAL)
Maps every alert to its supporting transaction evidence.
Required for audit trail and clickable SAR reports.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any


@dataclass
class EvidenceEntry:
    alert_id: str
    alert_name: str
    description: str
    severity: str
    transaction_ids: List[str]
    transaction_details: List[Dict[str, Any]]
    total_amount: float


@dataclass
class EvidenceMap:
    case_id: str
    evidence: Dict[str, EvidenceEntry]   # alert_name → EvidenceEntry
    transaction_index: Dict[str, Dict]   # txn_id → full txn dict


def build_evidence_map(case, alert_result) -> EvidenceMap:
    """
    Build a complete evidence map linking every alert to its supporting transactions.
    This is the core of the audit trail — answers "why did AI write what it wrote."
    """
    # Index all transactions by ID for fast lookup
    txn_index = {
        t.transaction_id: {
            "transaction_id": t.transaction_id,
            "date": t.date,
            "amount": t.amount,
            "currency": t.currency,
            "type": t.transaction_type,
            "counterparty": t.counterparty,
            "counterparty_bank": t.counterparty_bank,
            "country": t.country,
            "channel": t.channel,
            "narration": t.narration,
        }
        for t in case.transaction_history
    }

    evidence = {}
    for alert in alert_result.alerts:
        # Get full transaction details for this alert
        txn_details = [
            txn_index[txn_id]
            for txn_id in alert.supporting_transactions
            if txn_id in txn_index
        ]
        total_amount = sum(d["amount"] for d in txn_details)

        evidence[alert.alert_name] = EvidenceEntry(
            alert_id=alert.alert_id,
            alert_name=alert.alert_name,
            description=alert.description,
            severity=alert.severity,
            transaction_ids=alert.supporting_transactions,
            transaction_details=txn_details,
            total_amount=total_amount,
        )

    return EvidenceMap(
        case_id=case.case_id,
        evidence=evidence,
        transaction_index=txn_index,
    )


def evidence_map_to_dict(em: EvidenceMap) -> Dict[str, Any]:
    """Serialize EvidenceMap to dict for storage in PostgreSQL."""
    return {
        "case_id": em.case_id,
        "evidence": {
            name: {
                "alert_id": e.alert_id,
                "alert_name": e.alert_name,
                "description": e.description,
                "severity": e.severity,
                "transaction_ids": e.transaction_ids,
                "transaction_details": e.transaction_details,
                "total_amount": e.total_amount,
            }
            for name, e in em.evidence.items()
        },
        "transaction_index": em.transaction_index,
    }


def get_transactions_for_alert(em: EvidenceMap, alert_name: str) -> List[Dict]:
    """Retrieve transaction details for a specific alert — used in clickable report."""
    entry = em.evidence.get(alert_name)
    if not entry:
        return []
    return entry.transaction_details


def get_evidence_summary(em: EvidenceMap) -> str:
    """Generate a human-readable evidence summary for LLM prompt injection."""
    lines = []
    for name, entry in em.evidence.items():
        lines.append(
            f"Alert: {name.replace('_', ' ').title()} | "
            f"Severity: {entry.severity.upper()} | "
            f"Transactions: {', '.join(entry.transaction_ids)} | "
            f"Total: ₹{entry.total_amount:,.0f} | "
            f"Detail: {entry.description}"
        )
    return "\n".join(lines)
