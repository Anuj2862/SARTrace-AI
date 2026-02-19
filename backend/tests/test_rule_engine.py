import pytest
from backend.case_loader import parse_case
from backend.rule_engine import run_alert_engine

def test_rule_engine_high_value():
    case_data = {
        "case_id": "TEST_001",
        "customer_profile": {"name": "Test User"},
        "account_details": {"account_number": "12345", "account_type": "Savings"},
        "transaction_history": [
            {"transaction_id": "T1", "date": "2024-01-01", "amount": 1500000, "transaction_type": "credit", "counterparty": "None", "counterparty_bank": "None", "country": "India", "channel": "branch", "narration": "Test"}
        ],
        "alerts_triggered": [],
        "risk_indicators": [],
        "aml_typology": "none"
    }
    case = parse_case(case_data)
    result = run_alert_engine(case)
    
    alert_names = [a.alert_name for a in result.alerts]
    assert "high_value_alert" in alert_names
    assert result.risk_score >= 25

def test_rule_engine_structuring():
    case_data = {
        "case_id": "TEST_002",
        "customer_profile": {"name": "Test User"},
        "account_details": {"account_number": "12345", "account_type": "Savings"},
        "transaction_history": [
            {"transaction_id": f"T{i}", "date": "2024-01-01", "amount": 950000, "transaction_type": "credit", "counterparty": "None", "counterparty_bank": "None", "country": "India", "channel": "branch", "narration": "Test"}
            for i in range(3)
        ],
        "alerts_triggered": [],
        "risk_indicators": [],
        "aml_typology": "none"
    }
    case = parse_case(case_data)
    result = run_alert_engine(case)
    
    alert_names = [a.alert_name for a in result.alerts]
    assert "structuring_alert" in alert_names
    assert result.risk_level in ["high", "critical"]

def test_rule_engine_geo_risk():
    case_data = {
        "case_id": "TEST_003",
        "customer_profile": {"name": "Test User"},
        "account_details": {"account_number": "12345", "account_type": "Savings"},
        "transaction_history": [
            {"transaction_id": "T1", "date": "2024-01-01", "amount": 100000, "transaction_type": "credit", "counterparty": "None", "counterparty_bank": "None", "country": "Cayman Islands", "channel": "branch", "narration": "Test"}
        ],
        "alerts_triggered": [],
        "risk_indicators": [],
        "aml_typology": "none"
    }
    case = parse_case(case_data)
    result = run_alert_engine(case)
    
    alert_names = [a.alert_name for a in result.alerts]
    assert "geographic_risk_alert" in alert_names
