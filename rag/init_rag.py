"""
RAG Initialization Script
Embeds SAR templates and AML regulatory guidelines into ChromaDB.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag.rag_engine import add_documents, get_collection_count

SAR_TEMPLATES = [
    {
        "id": "template_structuring",
        "text": """SAR TEMPLATE — STRUCTURING / SMURFING
Subject has conducted multiple cash deposits in amounts just below the Currency Transaction Report (CTR) threshold of ₹10,00,000. This pattern, known as structuring or smurfing, is designed to evade mandatory reporting requirements under the Prevention of Money Laundering Act (PMLA) 2002. Each individual transaction appears legitimate but the aggregate pattern indicates deliberate avoidance of regulatory thresholds. The reporting entity is obligated to file this SAR under Rule 8 of the PML (Maintenance of Records) Rules, 2005.""",
    },
    {
        "id": "template_layering",
        "text": """SAR TEMPLATE — LAYERING
The subject account shows a pattern of rapid movement of funds — large credits followed immediately by equivalent debits or transfers to third-party accounts. This is consistent with the layering stage of money laundering, where illicit funds are moved through multiple accounts to obscure their origin. The velocity and timing of transactions, combined with the absence of legitimate business purpose, raises significant AML concerns. Per FATF Recommendation 20, this activity warrants immediate SAR filing.""",
    },
    {
        "id": "template_geographic_risk",
        "text": """SAR TEMPLATE — GEOGRAPHIC RISK / CROSS-BORDER TRANSACTIONS
Transactions have been identified involving jurisdictions designated as high-risk or non-cooperative by the Financial Action Task Force (FATF). These include countries with strategic AML/CFT deficiencies. Cross-border transfers to/from such jurisdictions without clear business justification constitute a red flag under RBI Master Direction on KYC (2016) and PMLA 2002. Enhanced due diligence is required and SAR filing is mandatory.""",
    },
    {
        "id": "template_high_value",
        "text": """SAR TEMPLATE — HIGH VALUE CASH TRANSACTIONS
The subject has conducted cash transactions exceeding ₹10,00,000 (Ten Lakh Rupees) which trigger mandatory Currency Transaction Report (CTR) filing obligations. Additionally, the source of funds for these high-value transactions cannot be verified through available KYC documentation. The transactions are inconsistent with the customer's declared income and occupation profile, raising concerns about the legitimacy of funds under Section 12 of the PMLA 2002.""",
    },
    {
        "id": "template_pep",
        "text": """SAR TEMPLATE — POLITICALLY EXPOSED PERSON (PEP)
The subject has been identified as a Politically Exposed Person (PEP) as defined under the Prevention of Money Laundering Act, 2002 and RBI KYC Master Direction. PEPs are subject to Enhanced Due Diligence (EDD) requirements. The transaction patterns observed are inconsistent with the subject's known legitimate income sources and public position. Pursuant to FATF Recommendation 12 and RBI guidelines, this SAR is filed to report suspicious transactions involving a PEP.""",
    },
]

AML_REGULATIONS = [
    {
        "id": "pmla_2002",
        "text": """PREVENTION OF MONEY LAUNDERING ACT (PMLA) 2002 — KEY PROVISIONS
Section 12: Reporting entities (banks, financial institutions) must maintain records of all transactions above prescribed thresholds and report suspicious transactions to FIU-IND.
Section 12A: Reporting entities must file Suspicious Transaction Reports (STRs) within 7 days of forming a suspicion.
Rule 8, PML Rules 2005: Every reporting entity shall furnish information of suspicious transactions to the Director, FIU-IND.
Threshold: Cash transactions above ₹10 lakh require CTR filing. All suspicious transactions regardless of amount require STR filing.""",
    },
    {
        "id": "fiu_ind_guidelines",
        "text": """FIU-IND REPORTING GUIDELINES
Suspicious Transaction Report (STR) must include: 1) Identity of the person conducting the transaction, 2) Nature and details of the transaction, 3) Reason for suspicion, 4) Supporting evidence.
STR must be filed within 7 working days of forming suspicion.
The report must be factual, objective, and based on observable evidence.
Confidentiality: Filing of STR must be kept confidential and not disclosed to the subject.
Format: Reports must follow the prescribed FIU-IND format and include all mandatory fields.""",
    },
    {
        "id": "fatf_recommendations",
        "text": """FATF RECOMMENDATIONS RELEVANT TO SAR FILING
Recommendation 20: Reporting suspicious transactions — If a financial institution suspects that funds are the proceeds of a criminal activity, it should be required to report promptly its suspicions to the financial intelligence unit (FIU).
Recommendation 10: Customer Due Diligence — Financial institutions should be prohibited from keeping anonymous accounts.
Recommendation 12: Politically Exposed Persons — Financial institutions should apply enhanced due diligence measures to PEPs.
Recommendation 13: Correspondent Banking — Apply enhanced due diligence to cross-border correspondent banking relationships.""",
    },
    {
        "id": "rbi_kyc_master_direction",
        "text": """RBI MASTER DIRECTION ON KYC (2016) — AML PROVISIONS
Risk Categorization: Customers must be categorized as Low, Medium, or High risk based on KYC parameters.
Enhanced Due Diligence (EDD): Required for High-risk customers, PEPs, and customers from high-risk countries.
Transaction Monitoring: Banks must have a robust transaction monitoring system to identify unusual patterns.
Red Flags: Transactions inconsistent with customer profile, frequent large cash transactions, multiple accounts with similar patterns, transactions with high-risk jurisdictions.
Record Keeping: All transaction records must be maintained for 5 years after the business relationship ends.""",
    },
    {
        "id": "aml_typologies",
        "text": """COMMON AML TYPOLOGIES AND RED FLAGS
1. STRUCTURING: Breaking large amounts into smaller transactions to avoid reporting thresholds. Red flag: Multiple deposits just below ₹10 lakh.
2. LAYERING: Moving funds through multiple accounts to obscure origin. Red flag: Rapid credit-debit cycles, multiple intermediary accounts.
3. SMURFING: Using multiple individuals to conduct transactions. Red flag: Multiple customers depositing similar amounts.
4. TRADE-BASED MONEY LAUNDERING: Over/under-invoicing of goods. Red flag: Transactions inconsistent with trade volumes.
5. SHELL COMPANIES: Using fictitious companies to move funds. Red flag: Transactions with companies having no apparent business activity.
6. REAL ESTATE: Purchasing property with illicit funds. Red flag: Cash purchases, rapid resale, below-market transactions.""",
    },
]


def initialize_rag():
    """Load all templates and regulations into ChromaDB."""
    print("[RAG Init] Starting knowledge base initialization...")

    # Add SAR templates
    docs = [t["text"] for t in SAR_TEMPLATES]
    ids = [t["id"] for t in SAR_TEMPLATES]
    metadatas = [{"type": "template", "category": t["id"]} for t in SAR_TEMPLATES]
    add_documents(docs, ids, metadatas)
    print(f"[RAG Init] Added {len(SAR_TEMPLATES)} SAR templates")

    # Add regulations
    docs = [r["text"] for r in AML_REGULATIONS]
    ids = [r["id"] for r in AML_REGULATIONS]
    metadatas = [{"type": "regulation", "category": r["id"]} for r in AML_REGULATIONS]
    add_documents(docs, ids, metadatas)
    print(f"[RAG Init] Added {len(AML_REGULATIONS)} regulatory documents")

    total = get_collection_count()
    print(f"[RAG Init] Knowledge base ready: {total} documents total")


if __name__ == "__main__":
    initialize_rag()
