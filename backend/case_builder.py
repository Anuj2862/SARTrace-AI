"""
Module 3: Case Builder Engine
Converts alerts + case data into a structured investigation case.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any
from datetime import datetime


@dataclass
class InvestigationCase:
    case_id: str
    case_summary: str
    suspicion_reason: str
    transaction_pattern: str
    risk_indicators: List[str]
    linked_transactions: List[str]
    total_suspicious_amount: float
    date_range: str
    customer_name: str
    customer_id: str
    account_number: str
    aml_typology: str
    risk_level: str
    alert_names: List[str]
    built_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


def build_case(case, alert_result) -> InvestigationCase:
    """
    Build a structured investigation case from raw case + alert engine output.
    """
    alerts = alert_result.alerts
    transactions = case.transaction_history
    cp = case.customer_profile
    ad = case.account_details

    # Collect all suspicious transaction IDs
    all_suspicious_txn_ids = list({
        txn_id
        for alert in alerts
        for txn_id in alert.supporting_transactions
    })

    # Suspicious transactions
    suspicious_txns = [t for t in transactions if t.transaction_id in all_suspicious_txn_ids]
    total_suspicious_amount = sum(t.amount for t in suspicious_txns)

    # Date range
    if transactions:
        dates = sorted([t.date[:10] for t in transactions])
        date_range = f"{dates[0]} to {dates[-1]}"
    else:
        date_range = "N/A"

    # Build human-readable case summary
    alert_names = [a.alert_name for a in alerts]
    case_summary = _build_case_summary(cp, ad, alerts, total_suspicious_amount, date_range)
    suspicion_reason = _build_suspicion_reason(alerts)
    transaction_pattern = _build_transaction_pattern(transactions, alerts)

    # Combine risk indicators from case + alerts
    risk_indicators = list(case.risk_indicators)
    for alert in alerts:
        risk_indicators.append(f"{alert.alert_name}: {alert.description}")
    risk_indicators = list(dict.fromkeys(risk_indicators))  # deduplicate

    return InvestigationCase(
        case_id=case.case_id,
        case_summary=case_summary,
        suspicion_reason=suspicion_reason,
        transaction_pattern=transaction_pattern,
        risk_indicators=risk_indicators,
        linked_transactions=all_suspicious_txn_ids,
        total_suspicious_amount=total_suspicious_amount,
        date_range=date_range,
        customer_name=cp.name,
        customer_id=cp.customer_id,
        account_number=ad.account_number,
        aml_typology=case.aml_typology,
        risk_level=alert_result.risk_level,
        alert_names=alert_names,
    )


def _build_case_summary(cp, ad, alerts, total_amount, date_range) -> str:
    alert_list = ", ".join({a.alert_name.replace("_", " ").title() for a in alerts})
    return (
        f"Customer {cp.name} (ID: {cp.customer_id}), {cp.occupation}, "
        f"holding {ad.account_type} account at {ad.branch} branch, "
        f"has been flagged for suspicious activity during {date_range}. "
        f"Total suspicious transaction value: ₹{total_amount:,.0f}. "
        f"Alerts triggered: {alert_list}."
    )


def _build_suspicion_reason(alerts) -> str:
    reasons = []
    for alert in alerts:
        reasons.append(f"• {alert.description}")
    return "\n".join(reasons) if reasons else "No specific suspicion reason identified."


def _build_transaction_pattern(transactions, alerts) -> str:
    if not transactions:
        return "No transactions available."

    credits = [t for t in transactions if t.transaction_type in ("credit", "deposit")]
    debits = [t for t in transactions if t.transaction_type in ("debit", "transfer")]
    foreign = [t for t in transactions if t.country != "India"]

    parts = []
    if credits:
        parts.append(f"{len(credits)} credit transactions totalling ₹{sum(t.amount for t in credits):,.0f}")
    if debits:
        parts.append(f"{len(debits)} debit/transfer transactions totalling ₹{sum(t.amount for t in debits):,.0f}")
    if foreign:
        countries = list({t.country for t in foreign})
        parts.append(f"cross-border transactions to/from {', '.join(countries)}")

    pattern = "; ".join(parts) if parts else "Mixed transaction activity"

    # Add alert-specific pattern notes
    alert_names = {a.alert_name for a in alerts}
    if "structuring_alert" in alert_names:
        pattern += ". Pattern consistent with structuring: multiple deposits just below ₹10 lakh CTR threshold."
    if "layering_alert" in alert_names:
        pattern += ". Rapid movement of funds (same-day credit and debit) consistent with layering."
    if "velocity_alert" in alert_names:
        pattern += ". Unusually high transaction frequency detected."

    return pattern
