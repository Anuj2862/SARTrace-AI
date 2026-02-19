from backend.case_loader import parse_case
from backend.rule_engine import run_alert_engine
from backend.case_builder import build_case
from backend.evidence_mapper import build_evidence_map

def test_case_build_flow():
    case_data = {
        "case_id": "TEST_FLOW",
        "customer_profile": {"name": "Test User", "customer_id": "C1"},
        "account_details": {"account_number": "A1", "account_type": "Savings", "branch": "B1"},
        "transaction_history": [
            {"transaction_id": "T1", "date": "2024-01-01", "amount": 2000000, "transaction_type": "credit", "counterparty": "X", "counterparty_bank": "Y", "country": "India", "channel": "branch", "narration": "Z"}
        ],
        "alerts_triggered": [],
        "risk_indicators": [],
        "aml_typology": "layering"
    }
    case = parse_case(case_data)
    alert_result = run_alert_engine(case)
    investigation_case = build_case(case, alert_result)
    evidence_map = build_evidence_map(case, alert_result)
    
    assert investigation_case.case_id == "TEST_FLOW"
    assert "high_value_alert" in investigation_case.alert_names
    assert "T1" in investigation_case.linked_transactions
    assert "high_value_alert" in evidence_map.evidence
    assert evidence_map.evidence["high_value_alert"].total_amount == 2000000
    assert investigation_case.customer_name == "Test User"
