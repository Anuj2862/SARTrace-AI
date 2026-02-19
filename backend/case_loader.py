"""
Module 1: Case Input Loader
Loads and validates suspicious activity case data from JSON.
"""
import json
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from pathlib import Path


@dataclass
class CustomerProfile:
    customer_id: str
    name: str
    dob: str
    nationality: str
    occupation: str
    pep_status: bool = False
    kyc_status: str = "verified"
    account_opening_date: str = ""
    risk_category: str = "medium"


@dataclass
class AccountDetails:
    account_number: str
    account_type: str
    branch: str
    ifsc_code: str
    balance: float
    currency: str = "INR"
    linked_accounts: List[str] = field(default_factory=list)


@dataclass
class Transaction:
    transaction_id: str
    date: str
    amount: float
    currency: str
    transaction_type: str   # credit/debit/transfer
    counterparty: str
    counterparty_bank: str
    country: str
    channel: str            # branch/online/atm
    narration: str
    reference: str = ""


@dataclass
class Case:
    case_id: str
    customer_profile: CustomerProfile
    account_details: AccountDetails
    transaction_history: List[Transaction]
    alerts_triggered: List[str]
    risk_indicators: List[str]
    aml_typology: str
    raw_data: Dict[str, Any] = field(default_factory=dict)


def load_case_from_file(filepath: str) -> Case:
    """Load a case from a JSON file."""
    with open(filepath, "r") as f:
        data = json.load(f)
    return parse_case(data)


def load_case_from_dict(data: Dict[str, Any]) -> Case:
    """Load a case from a dictionary (e.g., from API body)."""
    return parse_case(data)


def parse_case(data: Dict[str, Any]) -> Case:
    """Parse raw dict into structured Case object."""
    cp = data.get("customer_profile", {})
    customer_profile = CustomerProfile(
        customer_id=cp.get("customer_id", ""),
        name=cp.get("name", ""),
        dob=cp.get("dob", ""),
        nationality=cp.get("nationality", ""),
        occupation=cp.get("occupation", ""),
        pep_status=cp.get("pep_status", False),
        kyc_status=cp.get("kyc_status", "verified"),
        account_opening_date=cp.get("account_opening_date", ""),
        risk_category=cp.get("risk_category", "medium"),
    )

    ad = data.get("account_details", {})
    account_details = AccountDetails(
        account_number=ad.get("account_number", ""),
        account_type=ad.get("account_type", ""),
        branch=ad.get("branch", ""),
        ifsc_code=ad.get("ifsc_code", ""),
        balance=float(ad.get("balance", 0)),
        currency=ad.get("currency", "INR"),
        linked_accounts=ad.get("linked_accounts", []),
    )

    transactions = []
    for txn in data.get("transaction_history", []):
        transactions.append(Transaction(
            transaction_id=txn.get("transaction_id", ""),
            date=txn.get("date", ""),
            amount=float(txn.get("amount", 0)),
            currency=txn.get("currency", "INR"),
            transaction_type=txn.get("transaction_type", ""),
            counterparty=txn.get("counterparty", ""),
            counterparty_bank=txn.get("counterparty_bank", ""),
            country=txn.get("country", "India"),
            channel=txn.get("channel", "online"),
            narration=txn.get("narration", ""),
            reference=txn.get("reference", ""),
        ))

    return Case(
        case_id=data.get("case_id", ""),
        customer_profile=customer_profile,
        account_details=account_details,
        transaction_history=transactions,
        alerts_triggered=data.get("alerts_triggered", []),
        risk_indicators=data.get("risk_indicators", []),
        aml_typology=data.get("aml_typology", ""),
        raw_data=data,
    )
