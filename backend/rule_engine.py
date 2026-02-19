"""
Module 2: Rule-Based Alert Engine
Detects suspicious activity patterns without ML.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any
from collections import defaultdict
from datetime import datetime, timedelta

# ─── Thresholds ───────────────────────────────────────────────────────────────
HIGH_VALUE_THRESHOLD = 1_000_000       # ₹10 lakh
STRUCTURING_LOWER = 900_000            # Just below ₹10 lakh
STRUCTURING_UPPER = 999_999
STRUCTURING_MIN_COUNT = 3             # 3+ such transactions
VELOCITY_WINDOW_HOURS = 24
VELOCITY_MAX_TRANSACTIONS = 5
FOREIGN_COUNTRIES = {
    "UAE", "Switzerland", "Cayman Islands", "British Virgin Islands",
    "Panama", "Bahamas", "Seychelles", "Mauritius", "Singapore",
    "Hong Kong", "Liechtenstein", "Isle of Man", "Jersey"
}
ROUND_AMOUNT_THRESHOLD = 500_000      # Round amounts above this are suspicious


@dataclass
class Alert:
    alert_id: str
    alert_name: str
    description: str
    severity: str          # low / medium / high / critical
    supporting_transactions: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AlertEngineResult:
    alerts: List[Alert]
    risk_score: int        # 0–100
    risk_level: str        # low / medium / high / critical


def run_alert_engine(case) -> AlertEngineResult:
    """
    Run all detection rules against a case.
    Returns list of triggered alerts and overall risk score.
    """
    alerts = []
    transactions = case.transaction_history

    alerts.extend(_check_high_value(transactions))
    alerts.extend(_check_structuring(transactions))
    alerts.extend(_check_geographic_risk(transactions))
    alerts.extend(_check_velocity(transactions))
    alerts.extend(_check_round_amounts(transactions))
    alerts.extend(_check_pep(case.customer_profile, transactions))
    alerts.extend(_check_layering(transactions))

    risk_score = _calculate_risk_score(alerts, case)
    risk_level = _risk_level(risk_score)

    return AlertEngineResult(alerts=alerts, risk_score=risk_score, risk_level=risk_level)


# ─── Individual Rules ─────────────────────────────────────────────────────────

def _check_high_value(transactions) -> List[Alert]:
    alerts = []
    for txn in transactions:
        if txn.amount >= HIGH_VALUE_THRESHOLD:
            alerts.append(Alert(
                alert_id=f"HV_{txn.transaction_id}",
                alert_name="high_value_alert",
                description=f"Single transaction of ₹{txn.amount:,.0f} exceeds ₹10 lakh threshold",
                severity="high",
                supporting_transactions=[txn.transaction_id],
                metadata={"amount": txn.amount, "date": txn.date, "type": txn.transaction_type}
            ))
    return alerts


def _check_structuring(transactions) -> List[Alert]:
    """Detect multiple deposits just below reporting threshold (structuring/smurfing)."""
    structured = [
        t for t in transactions
        if STRUCTURING_LOWER <= t.amount <= STRUCTURING_UPPER
        and t.transaction_type in ("credit", "deposit")
    ]
    if len(structured) >= STRUCTURING_MIN_COUNT:
        return [Alert(
            alert_id="STRUCT_001",
            alert_name="structuring_alert",
            description=f"{len(structured)} deposits between ₹9L–₹9.99L detected — possible structuring to avoid CTR",
            severity="critical",
            supporting_transactions=[t.transaction_id for t in structured],
            metadata={"count": len(structured), "total": sum(t.amount for t in structured)}
        )]
    return []


def _check_geographic_risk(transactions) -> List[Alert]:
    """Flag transactions involving high-risk jurisdictions."""
    foreign_txns = [t for t in transactions if t.country in FOREIGN_COUNTRIES]
    if foreign_txns:
        countries = list({t.country for t in foreign_txns})
        return [Alert(
            alert_id="GEO_001",
            alert_name="geographic_risk_alert",
            description=f"Transactions to/from high-risk jurisdictions: {', '.join(countries)}",
            severity="high",
            supporting_transactions=[t.transaction_id for t in foreign_txns],
            metadata={"countries": countries, "count": len(foreign_txns)}
        )]
    return []


def _check_velocity(transactions) -> List[Alert]:
    """Detect unusually high transaction frequency in 24-hour windows."""
    if not transactions:
        return []

    # Group by date
    date_groups = defaultdict(list)
    for txn in transactions:
        try:
            date = txn.date[:10]  # YYYY-MM-DD
            date_groups[date].append(txn)
        except Exception:
            continue

    alerts = []
    for date, txns in date_groups.items():
        if len(txns) >= VELOCITY_MAX_TRANSACTIONS:
            alerts.append(Alert(
                alert_id=f"VEL_{date}",
                alert_name="velocity_alert",
                description=f"{len(txns)} transactions on {date} — unusually high frequency",
                severity="medium",
                supporting_transactions=[t.transaction_id for t in txns],
                metadata={"date": date, "count": len(txns), "total_value": sum(t.amount for t in txns)}
            ))
    return alerts


def _check_round_amounts(transactions) -> List[Alert]:
    """Flag suspiciously round large amounts (e.g., exactly ₹5,00,000)."""
    round_txns = [
        t for t in transactions
        if t.amount >= ROUND_AMOUNT_THRESHOLD and t.amount % 100_000 == 0
    ]
    if len(round_txns) >= 2:
        return [Alert(
            alert_id="ROUND_001",
            alert_name="round_amount_alert",
            description=f"{len(round_txns)} transactions with suspiciously round amounts detected",
            severity="medium",
            supporting_transactions=[t.transaction_id for t in round_txns],
            metadata={"count": len(round_txns)}
        )]
    return []


def _check_pep(customer_profile, transactions) -> List[Alert]:
    """Flag if customer is a Politically Exposed Person."""
    if customer_profile.pep_status:
        return [Alert(
            alert_id="PEP_001",
            alert_name="pep_alert",
            description=f"Customer {customer_profile.name} is a Politically Exposed Person (PEP) — enhanced due diligence required",
            severity="high",
            supporting_transactions=[t.transaction_id for t in transactions],
            metadata={"customer_id": customer_profile.customer_id}
        )]
    return []


def _check_layering(transactions) -> List[Alert]:
    """Detect rapid movement of funds (credit then immediate debit)."""
    credits = {t.date[:10]: t for t in transactions if t.transaction_type in ("credit", "deposit")}
    debits = {t.date[:10]: t for t in transactions if t.transaction_type in ("debit", "transfer")}

    same_day_pairs = []
    for date in credits:
        if date in debits:
            same_day_pairs.append((credits[date], debits[date]))

    if len(same_day_pairs) >= 2:
        txn_ids = []
        for c, d in same_day_pairs:
            txn_ids.extend([c.transaction_id, d.transaction_id])
        return [Alert(
            alert_id="LAYER_001",
            alert_name="layering_alert",
            description=f"Funds received and immediately transferred out on {len(same_day_pairs)} occasions — possible layering",
            severity="high",
            supporting_transactions=txn_ids,
            metadata={"same_day_pairs": len(same_day_pairs)}
        )]
    return []


# ─── Risk Scoring ─────────────────────────────────────────────────────────────

SEVERITY_SCORES = {"low": 5, "medium": 15, "high": 25, "critical": 40}

def _calculate_risk_score(alerts: List[Alert], case) -> int:
    base = sum(SEVERITY_SCORES.get(a.severity, 0) for a in alerts)
    # Boost for PEP
    if case.customer_profile.pep_status:
        base += 10
    # Boost for high-risk typology
    if case.aml_typology in ("layering", "structuring", "trade_based"):
        base += 10
    return min(base, 100)


def _risk_level(score: int) -> str:
    if score >= 70:
        return "critical"
    elif score >= 45:
        return "high"
    elif score >= 20:
        return "medium"
    return "low"
