"""
SAR Narrative Generator — Streamlit UI
Multi-role interface: Analyst, Manager, Auditor, Parallel Demo
"""
import streamlit as st
import requests
import json
import pandas as pd
from datetime import datetime
import time
import os

# ─── Config ───────────────────────────────────────────────────────────────────
API_BASE = "http://localhost:8080"
DATASET_DIR = os.path.join(os.path.dirname(__file__), "..", "dataset")

st.set_page_config(
    page_title="SAR Narrative Generator",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

.main-header {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    padding: 24px 32px; border-radius: 12px; margin-bottom: 24px; color: white;
}
.main-header h1 { font-size: 26px; font-weight: 700; margin: 0; }
.main-header p { font-size: 13px; opacity: 0.7; margin: 6px 0 0; }

.metric-card {
    background: white; border-radius: 10px; padding: 18px 20px;
    border-left: 4px solid; box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    margin-bottom: 12px;
}
.metric-card.critical { border-color: #ff4757; }
.metric-card.high { border-color: #ff6b35; }
.metric-card.medium { border-color: #ffa502; }
.metric-card.low { border-color: #2ed573; }
.metric-card h3 { font-size: 13px; color: #636e72; font-weight: 600; margin: 0 0 4px; }
.metric-card .value { font-size: 24px; font-weight: 700; color: #1a1a2e; }

.alert-badge {
    display: inline-block; padding: 3px 10px; border-radius: 12px;
    font-size: 11px; font-weight: 600; margin: 2px;
}
.alert-badge.critical { background: #ffe0e3; color: #c0392b; }
.alert-badge.high { background: #ffeaa7; color: #d35400; }
.alert-badge.medium { background: #fff3cd; color: #856404; }

.status-pill {
    display: inline-block; padding: 4px 14px; border-radius: 20px;
    font-size: 12px; font-weight: 600;
}
.status-pill.draft { background: #fff3cd; color: #856404; }
.status-pill.submitted { background: #cce5ff; color: #004085; }
.status-pill.approved { background: #d4edda; color: #155724; }
.status-pill.rejected { background: #f8d7da; color: #721c24; }

.audit-event {
    background: #f8f9fa; border-radius: 8px; padding: 12px 16px;
    margin-bottom: 8px; border-left: 3px solid #0f3460;
}
.audit-event .event-type { font-weight: 700; color: #0f3460; font-size: 13px; }
.audit-event .event-time { color: #636e72; font-size: 11px; }

.sar-text-box {
    background: #f8f9fa; border: 1px solid #dee2e6; border-radius: 8px;
    padding: 20px; font-family: 'Georgia', serif; line-height: 1.8;
    font-size: 14px; white-space: pre-wrap;
}

.job-card {
    background: white; border-radius: 8px; padding: 14px 18px;
    border: 1px solid #e9ecef; margin-bottom: 8px;
    display: flex; justify-content: space-between; align-items: center;
}
</style>
""", unsafe_allow_html=True)


# ─── Session State ────────────────────────────────────────────────────────────
if "token" not in st.session_state:
    st.session_state.token = None
if "role" not in st.session_state:
    st.session_state.role = None
if "username" not in st.session_state:
    st.session_state.username = None
if "full_name" not in st.session_state:
    st.session_state.full_name = None


# ─── API Helpers ──────────────────────────────────────────────────────────────
def api_headers():
    return {"Authorization": f"Bearer {st.session_state.token}"}


def api_get(path, params=None):
    try:
        r = requests.get(f"{API_BASE}{path}", headers=api_headers(), params=params, timeout=30)
        return r.json() if r.ok else None
    except Exception as e:
        st.error(f"API Error: {e}")
        return None


def api_post(path, data=None, json_data=None):
    try:
        r = requests.post(f"{API_BASE}{path}", headers=api_headers(), data=data, json=json_data, timeout=120)
        return r.json(), r.ok
    except Exception as e:
        st.error(f"API Error: {e}")
        return None, False


def api_put(path, json_data=None):
    try:
        r = requests.put(f"{API_BASE}{path}", headers=api_headers(), json=json_data, timeout=30)
        return r.json(), r.ok
    except Exception as e:
        st.error(f"API Error: {e}")
        return None, False


def api_get_raw(path):
    """Fetch raw bytes from API (for file downloads)."""
    try:
        r = requests.get(f"{API_BASE}{path}", headers=api_headers(), timeout=60)
        if r.ok:
            return r.content, r.headers.get("content-type", "application/octet-stream")
        return None, None
    except Exception as e:
        st.error(f"Download Error: {e}")
        return None, None


# ─── Login Page ───────────────────────────────────────────────────────────────
def show_login():
    st.markdown("""
    <div class="main-header">
        <h1>🏦 SAR Narrative Generator</h1>
        <p>Explainable AI System for AML Compliance | FIU-IND Reporting</p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        st.markdown("### 🔐 Login")
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="analyst1 / manager1 / auditor1")
            password = st.text_input("Password", type="password", placeholder="password")
            submitted = st.form_submit_button("Login →", use_container_width=True)

        if submitted:
            try:
                r = requests.post(
                    f"{API_BASE}/auth/login",
                    data={"username": username, "password": password},
                    timeout=10,
                )
                if r.ok:
                    data = r.json()
                    st.session_state.token = data["access_token"]
                    st.session_state.role = data["role"]
                    st.session_state.username = username
                    st.session_state.full_name = data.get("full_name", username)
                    st.success(f"✅ Welcome, {data.get('full_name', username)}!")
                    st.rerun()
                else:
                    st.error("❌ Invalid credentials. Try: analyst1 / manager1 / auditor1 with password 'password'")
            except Exception as e:
                st.error(f"❌ Cannot connect to backend. Start the API server first.\n\n`cd /path/to/SAR && python -m uvicorn backend.app:app --port 8080`")

        st.markdown("---")
        st.markdown("**Demo Accounts:**")
        st.markdown("""
        | Username | Password | Role |
        |----------|----------|------|
        | `analyst1` | `password` | Analyst — upload & edit SARs |
        | `manager1` | `password` | Manager — approve/reject |
        | `auditor1` | `password` | Auditor — view audit trail |
        """)


# ─── Sidebar ──────────────────────────────────────────────────────────────────
def show_sidebar():
    with st.sidebar:
        st.markdown(f"""
        <div style="background:linear-gradient(135deg,#1a1a2e,#0f3460);padding:16px;border-radius:10px;color:white;margin-bottom:16px">
            <div style="font-size:11px;opacity:0.7">Logged in as</div>
            <div style="font-size:16px;font-weight:700">{st.session_state.full_name}</div>
            <div style="font-size:12px;background:rgba(255,255,255,0.2);padding:2px 8px;border-radius:10px;display:inline-block;margin-top:4px">{st.session_state.role.upper()}</div>
        </div>
        """, unsafe_allow_html=True)

        role = st.session_state.role
        pages = []

        if role in ("analyst", "admin"):
            pages += ["📤 Upload Case", "📋 My Cases", "✏️ Edit SAR"]
        if role in ("manager", "admin"):
            pages += ["🔍 Review Queue", "✅ Approve / Reject"]
        if role in ("auditor", "admin"):
            pages += ["🔎 Audit Trail", "🧠 Reasoning Chain"]
        pages += ["⚡ Parallel Demo", "📊 Dashboard"]

        page = st.radio("Navigation", pages, label_visibility="collapsed")

        st.markdown("---")
        if st.button("🚪 Logout", use_container_width=True):
            for key in ["token", "role", "username", "full_name"]:
                st.session_state[key] = None
            st.rerun()

        return page


# ─── Page: Upload Case ────────────────────────────────────────────────────────
def page_upload():
    st.markdown("## 📤 Upload Case & Generate SAR")
    st.markdown("Upload a suspicious activity case JSON to trigger the full SAR generation pipeline.")

    tab1, tab2 = st.tabs(["📁 Load Sample Case", "📝 Paste JSON"])

    with tab1:
        sample_files = [f for f in os.listdir(DATASET_DIR) if f.endswith(".json")] if os.path.exists(DATASET_DIR) else []
        if sample_files:
            selected = st.selectbox("Select sample case:", sample_files)
            if st.button("🚀 Load & Generate SAR", use_container_width=True, type="primary"):
                with open(os.path.join(DATASET_DIR, selected)) as f:
                    case_data = json.load(f)
                _submit_case(case_data)
        else:
            st.warning("No sample files found in /dataset/")

    with tab2:
        json_text = st.text_area("Paste case JSON:", height=300, placeholder='{"case_id": "CASE-001", ...}')
        if st.button("🚀 Generate SAR from JSON", use_container_width=True, type="primary"):
            try:
                case_data = json.loads(json_text)
                _submit_case(case_data)
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {e}")


def _submit_case(case_data):
    case_id = case_data.get("case_id", "unknown")
    with st.spinner(f"🤖 Generating SAR for {case_id}... (LLM may take 30-60s)"):
        result, ok = api_post("/cases/upload", json_data={"case_data": case_data})

    if ok and result:
        st.success(f"✅ SAR Draft Generated for **{case_id}**")
        col1, col2, col3 = st.columns(3)
        col1.metric("Risk Score", f"{result.get('risk_score', 0)}/100")
        col2.metric("Risk Level", result.get('risk_level', 'N/A').upper())
        col3.metric("Alerts Triggered", result.get('alerts_count', 0))

        st.markdown("**Alerts:**")
        for alert in result.get("alerts", []):
            st.markdown(f"🚨 `{alert}`")

        st.markdown("**SAR Preview:**")
        st.markdown(f"```\n{result.get('narrative_preview', '')}\n```")

        st.info(f"Navigate to **✏️ Edit SAR** to review and edit the full draft for case `{case_id}`")
    elif result and "detail" in result:
        if "already exists" in str(result["detail"]):
            st.warning(f"⚠️ Case `{case_id}` already exists. Navigate to Edit SAR to view it.")
        else:
            st.error(f"❌ Error: {result['detail']}")


# ─── Page: My Cases ───────────────────────────────────────────────────────────
def page_my_cases():
    st.markdown("## 📋 All Cases")
    cases = api_get("/cases")
    if not cases:
        st.info("No cases found. Upload a case to get started.")
        return

    df = pd.DataFrame(cases)
    if df.empty:
        st.info("No cases yet.")
        return

    # Color-code risk levels
    def risk_color(val):
        colors = {"critical": "background-color: #ffe0e3", "high": "background-color: #ffeaa7",
                  "medium": "background-color: #fff3cd", "low": "background-color: #d4edda"}
        return colors.get(str(val).lower(), "")

    st.dataframe(
        df[["case_id", "customer_name", "risk_level", "risk_score", "status", "created_at"]].rename(columns={
            "case_id": "Case ID", "customer_name": "Customer", "risk_level": "Risk Level",
            "risk_score": "Score", "status": "Status", "created_at": "Created"
        }),
        use_container_width=True,
        hide_index=True,
    )


# ─── Page: Edit SAR ───────────────────────────────────────────────────────────
def page_edit_sar():
    st.markdown("## ✏️ Edit SAR Draft")

    cases = api_get("/cases")
    if not cases:
        st.info("No cases available.")
        return

    case_options = {f"{c['case_id']} — {c['customer_name']} ({c['status']})": c['case_id'] for c in cases}
    selected_label = st.selectbox("Select Case:", list(case_options.keys()))
    case_id = case_options[selected_label]

    col1, col2 = st.columns([2, 1])

    with col1:
        sar = api_get(f"/cases/{case_id}/sar")
        if not sar:
            st.warning("No SAR found for this case.")
            return

        st.markdown(f"**Status:** `{sar['status']}` | **Version:** {sar['version']}")

        if sar["status"] in ("draft", "rejected"):
            edited_text = st.text_area(
                "SAR Narrative (editable):",
                value=sar.get("final_text", ""),
                height=420,
                key="sar_editor"
            )
            edit_summary = st.text_input("Edit summary:", placeholder="e.g., Corrected transaction amounts")

            col_save, col_submit = st.columns(2)
            with col_save:
                if st.button("💾 Save Draft", use_container_width=True):
                    result, ok = api_put(f"/cases/{case_id}/sar", json_data={
                        "edited_text": edited_text,
                        "edit_summary": edit_summary or "Manual edit by analyst"
                    })
                    if ok:
                        st.success("✅ SAR saved successfully")
                    else:
                        st.error("❌ Save failed")

            with col_submit:
                if st.button("📨 Submit for Review", use_container_width=True, type="primary"):
                    api_put(f"/cases/{case_id}/sar", json_data={"edited_text": edited_text, "edit_summary": "Final edit before submission"})
                    result, ok = api_post(f"/cases/{case_id}/submit")
                    if ok:
                        st.success("✅ SAR submitted for manager review!")
                        st.rerun()
                    else:
                        st.error("❌ Submit failed")

            # ── AI Refinement Section ──────────────────────────────────────
            st.markdown("---")
            st.markdown("""
<div style="background:linear-gradient(135deg,#0f3460,#16213e);padding:16px 20px;border-radius:12px;margin-bottom:12px">
    <div style="color:white;font-size:16px;font-weight:700">✨ AI Refinement Assistant</div>
    <div style="color:rgba(255,255,255,0.7);font-size:13px;margin-top:4px">
        Describe what you'd like improved and the AI will rewrite the entire narrative for you to review.
    </div>
</div>
""", unsafe_allow_html=True)

            # Quick-prompt chips
            st.markdown("**Quick prompts:**")
            chip_cols = st.columns(4)
            quick_prompts = [
                "Make the language more formal and regulatory",
                "Add more detail on the transaction patterns",
                "Strengthen the reason-for-suspicion section",
                "Add a risk mitigation recommendations section",
                "Make it more concise — reduce to key facts only",
                "Expand the supporting evidence section",
                "Add references to PMLA 2002 provisions",
                "Improve the conclusion with filing urgency",
            ]
            if "refine_instruction" not in st.session_state:
                st.session_state.refine_instruction = ""

            for i, chip in enumerate(quick_prompts[:4]):
                with chip_cols[i % 4]:
                    if st.button(f"💡 {chip[:28]}…", key=f"chip_{i}", use_container_width=True):
                        st.session_state.refine_instruction = chip

            refine_instruction = st.text_area(
                "Your instruction to the AI:",
                value=st.session_state.refine_instruction,
                height=100,
                placeholder="e.g., Add more detail about the structuring pattern and mention the 10-day window explicitly. Also improve the formal tone throughout.",
                key="refine_box"
            )

            if st.button("✨ Refine with AI", use_container_width=True, type="primary", key="refine_btn"):
                if not refine_instruction.strip():
                    st.warning("Please enter an instruction for the AI.")
                else:
                    with st.spinner("🤖 AI is rewriting the narrative... (30–60s)"):
                        result, ok = api_post(f"/cases/{case_id}/sar/refine", json_data={
                            "instruction": refine_instruction.strip(),
                            "current_text": edited_text,  # Send current (possibly unsaved) editor content
                        })

                    if ok and result:
                        refined = result.get("refined_text", "")
                        st.session_state["refined_text_preview"] = refined
                        st.session_state["refine_instruction_used"] = refine_instruction
                        st.success("✅ Narrative refined! Review below and click **Apply** to load it into the editor.")
                    else:
                        err = (result or {}).get("detail", "Unknown error")
                        st.error(f"❌ Refinement failed: {err}")

            # Show preview + apply button if we have a refined result
            if st.session_state.get("refined_text_preview"):
                st.markdown("#### 👁️ Refined Narrative Preview")
                st.info(f"**Instruction applied:** {st.session_state.get('refine_instruction_used','')}")

                prev_col, curr_col = st.columns(2)
                with prev_col:
                    st.markdown("**Before (current):**")
                    st.markdown(
                        f'<div style="background:#fff5f5;border:1px solid #ffc0c0;border-radius:8px;padding:14px;'
                        f'font-size:13px;max-height:320px;overflow-y:auto;white-space:pre-wrap;font-family:Georgia,serif">'
                        f'{edited_text[:2000]}{"…" if len(edited_text) > 2000 else ""}</div>',
                        unsafe_allow_html=True
                    )
                with curr_col:
                    st.markdown("**After (refined):**")
                    refined_preview = st.session_state["refined_text_preview"]
                    st.markdown(
                        f'<div style="background:#f0fff4;border:1px solid #a8d8a8;border-radius:8px;padding:14px;'
                        f'font-size:13px;max-height:320px;overflow-y:auto;white-space:pre-wrap;font-family:Georgia,serif">'
                        f'{refined_preview[:2000]}{"…" if len(refined_preview) > 2000 else ""}</div>',
                        unsafe_allow_html=True
                    )

                apply_col, discard_col = st.columns(2)
                with apply_col:
                    if st.button("✅ Apply — Load into Editor", use_container_width=True, type="primary", key="apply_refined"):
                        # Save refined text to DB immediately
                        save_result, save_ok = api_put(f"/cases/{case_id}/sar", json_data={
                            "edited_text": st.session_state["refined_text_preview"],
                            "edit_summary": f"AI refinement: {st.session_state.get('refine_instruction_used','')[:80]}"
                        })
                        if save_ok:
                            st.session_state.pop("refined_text_preview", None)
                            st.session_state.pop("refine_instruction_used", None)
                            st.session_state.pop("refine_instruction", None)
                            st.success("✅ Refined narrative applied and saved!")
                            st.rerun()
                        else:
                            st.error("❌ Failed to save refined text.")
                with discard_col:
                    if st.button("🗑️ Discard Refinement", use_container_width=True, key="discard_refined"):
                        st.session_state.pop("refined_text_preview", None)
                        st.session_state.pop("refine_instruction_used", None)
                        st.rerun()


        else:
            st.markdown('<div class="sar-text-box">' + (sar.get("final_text", "") or "").replace("\n", "<br>") + '</div>', unsafe_allow_html=True)
            if sar.get("reviewer_comments"):
                st.info(f"💬 Reviewer comments: {sar['reviewer_comments']}")

    with col2:
        st.markdown("### 🗂️ Case Details")
        case_detail = api_get(f"/cases/{case_id}")
        if case_detail:
            alerts = case_detail.get("alerts_triggered", [])
            st.markdown("**Alerts Triggered:**")
            for alert in (alerts or []):
                sev = alert.get("severity", "medium")
                st.markdown(f'<span class="alert-badge {sev}">🚨 {alert.get("name", alert)}</span>', unsafe_allow_html=True)

            risk_score = case_detail.get("risk_score", 0)
            st.markdown(f"\n**Risk Score:** {risk_score}/100")
            st.progress(risk_score / 100)

        st.markdown("### 📄 Download Report")

        # Option 1: HTML download (always works)
        html_bytes, _ = api_get_raw(f"/cases/{case_id}/report")
        if html_bytes:
            st.download_button(
                label="📥 Download HTML Report",
                data=html_bytes,
                file_name=f"SAR_{case_id}.html",
                mime="text/html",
                use_container_width=True,
            )

        # Option 2: Open print-to-PDF page (browser handles Save as PDF)
        pdf_url = f"{API_BASE}/cases/{case_id}/report/download?token={st.session_state.token}"
        st.markdown(
            f'<a href="{API_BASE}/cases/{case_id}/report/download" target="_blank" '
            f'style="display:block;width:100%;text-align:center;padding:10px;'
            f'background:#0f3460;color:white;border-radius:8px;text-decoration:none;'
            f'font-weight:600;margin-top:8px">🖨️ Open &amp; Print to PDF</a>',
            unsafe_allow_html=True
        )
        st.caption("⬆️ Use Ctrl+P → 'Save as PDF' in the print dialog")


# ─── Page: Review Queue ───────────────────────────────────────────────────────
def page_review_queue():
    st.markdown("## 🔍 Manager Review Queue")
    cases = api_get("/cases")
    if not cases:
        st.info("No cases.")
        return

    pending = [c for c in cases if c["status"] in ("under_review", "submitted")]
    if not pending:
        st.success("✅ No pending reviews!")
        return

    st.markdown(f"**{len(pending)} case(s) awaiting review:**")
    for case in pending:
        with st.expander(f"📋 {case['case_id']} — {case['customer_name']} | Risk: {case.get('risk_level','?').upper()}"):
            sar = api_get(f"/cases/{case['case_id']}/sar")
            if sar:
                st.markdown('<div class="sar-text-box">' + (sar.get("final_text", "") or "").replace("\n", "<br>") + '</div>', unsafe_allow_html=True)


# ─── Page: Approve / Reject ───────────────────────────────────────────────────
def page_approve_reject():
    st.markdown("## ✅ Approve / Reject SAR")

    cases = api_get("/cases")
    if not cases:
        st.info("No cases.")
        return

    reviewable = [c for c in cases if c["status"] in ("under_review", "submitted", "draft")]
    if not reviewable:
        st.info("No cases pending review.")
        return

    case_options = {f"{c['case_id']} — {c['customer_name']} ({c['status']})": c['case_id'] for c in reviewable}
    selected_label = st.selectbox("Select Case:", list(case_options.keys()))
    case_id = case_options[selected_label]

    sar = api_get(f"/cases/{case_id}/sar")
    if sar:
        st.markdown("**SAR Narrative:**")
        st.markdown('<div class="sar-text-box">' + (sar.get("final_text", "") or "").replace("\n", "<br>") + '</div>', unsafe_allow_html=True)

        # Download buttons for manager review
        dl_col1, dl_col2 = st.columns(2)
        with dl_col1:
            html_bytes, _ = api_get_raw(f"/cases/{case_id}/report")
            if html_bytes:
                st.download_button(
                    label="📥 Download HTML Report",
                    data=html_bytes,
                    file_name=f"SAR_{case_id}.html",
                    mime="text/html",
                    use_container_width=True,
                    key="mgr_dl_html"
                )
        with dl_col2:
            st.markdown(
                f'<a href="{API_BASE}/cases/{case_id}/report/download" target="_blank" '
                f'style="display:block;text-align:center;padding:8px 4px;background:#0f3460;'
                f'color:white;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px">🖨️ Print to PDF</a>',
                unsafe_allow_html=True
            )

    st.markdown("---")
    comments = st.text_area("Comments / Reason:", placeholder="Add review comments...")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Approve SAR", use_container_width=True, type="primary"):
            result, ok = api_post(f"/cases/{case_id}/approve", json_data={"comments": comments})
            if ok:
                st.success(f"✅ SAR for {case_id} APPROVED!")
                st.balloons()
            else:
                st.error("❌ Approval failed")

    with col2:
        if st.button("❌ Reject SAR", use_container_width=True):
            if not comments:
                st.warning("Please provide a reason for rejection.")
            else:
                result, ok = api_post(f"/cases/{case_id}/reject", json_data={"comments": comments})
                if ok:
                    st.warning(f"SAR for {case_id} REJECTED. Returned to analyst.")
                else:
                    st.error("❌ Rejection failed")


# ─── Page: Audit Trail ────────────────────────────────────────────────────────
def page_audit_trail():
    st.markdown("## 🔎 Audit Trail")

    tab1, tab2 = st.tabs(["📋 Case Audit Trail", "📜 All System Logs"])

    with tab1:
        cases = api_get("/cases")
        if not cases:
            st.info("No cases.")
            return

        case_options = {f"{c['case_id']} — {c['customer_name']}": c['case_id'] for c in cases}
        selected_label = st.selectbox("Select Case:", list(case_options.keys()))
        case_id = case_options[selected_label]

        trail = api_get(f"/cases/{case_id}/audit")
        if trail:
            events = trail.get("audit_trail", [])
            st.markdown(f"**{len(events)} events logged for case `{case_id}`:**")

            for event in events:
                event_type = event.get("event_type", "")
                timestamp = event.get("timestamp", "")
                payload = event.get("payload", {})

                icon_map = {
                    "case_loaded": "📥", "alerts_triggered": "🚨", "case_built": "🏗️",
                    "evidence_mapped": "🗺️", "rag_retrieved": "📚", "prompt_sent": "📤",
                    "llm_response": "🤖", "sar_draft_created": "📝", "user_edit": "✏️",
                    "sar_submitted": "📨", "sar_approved": "✅", "sar_rejected": "❌",
                    "report_generated": "📄", "user_login": "🔐",
                }
                icon = icon_map.get(event_type, "📌")

                with st.expander(f"{icon} **{event_type.replace('_', ' ').title()}** — {timestamp[:19] if timestamp else 'N/A'}"):
                    if payload:
                        # Show key fields prominently
                        if "prompt" in payload:
                            st.markdown("**Prompt sent to LLM:**")
                            st.code(payload["prompt"][:1000] + ("..." if len(payload.get("prompt","")) > 1000 else ""), language="text")
                        elif "response" in payload:
                            st.markdown("**LLM Response:**")
                            st.code(payload["response"][:1000] + ("..." if len(payload.get("response","")) > 1000 else ""), language="text")
                        else:
                            st.json(payload)

    with tab2:
        logs = api_get("/audit/logs", params={"limit": 100})
        if logs:
            all_logs = logs.get("logs", [])
            if all_logs:
                df = pd.DataFrame(all_logs)[["id", "case_id", "event_type", "user_id", "timestamp"]]
                st.dataframe(df, use_container_width=True, hide_index=True)
            else:
                st.info("No logs yet.")


# ─── Page: Reasoning Chain ────────────────────────────────────────────────────
def page_reasoning():
    st.markdown("## 🧠 AI Reasoning Chain")
    st.markdown("*Why did the AI write what it wrote?*")

    cases = api_get("/cases")
    if not cases:
        st.info("No cases.")
        return

    case_options = {f"{c['case_id']} — {c['customer_name']}": c['case_id'] for c in cases}
    selected_label = st.selectbox("Select Case:", list(case_options.keys()))
    case_id = case_options[selected_label]

    chain = api_get(f"/cases/{case_id}/reasoning")
    if not chain:
        st.warning("No reasoning chain found.")
        return

    # Visual pipeline
    steps = chain.get("steps", [])
    st.markdown("### 🔗 Decision Pipeline")

    pipeline_icons = {
        "case_loaded": ("📥", "Case Loaded", "#3498db"),
        "alerts_triggered": ("🚨", "Alerts Triggered", "#e74c3c"),
        "case_built": ("🏗️", "Case Built", "#9b59b6"),
        "evidence_mapped": ("🗺️", "Evidence Mapped", "#e67e22"),
        "rag_retrieved": ("📚", "RAG Context", "#1abc9c"),
        "prompt_sent": ("📤", "Prompt Sent", "#2980b9"),
        "llm_response": ("🤖", "LLM Generated", "#27ae60"),
        "sar_draft_created": ("📝", "Draft Created", "#16a085"),
        "user_edit": ("✏️", "User Edited", "#f39c12"),
        "sar_submitted": ("📨", "Submitted", "#8e44ad"),
        "sar_approved": ("✅", "Approved", "#27ae60"),
        "sar_rejected": ("❌", "Rejected", "#e74c3c"),
    }

    cols = st.columns(min(len(steps), 6))
    for i, step in enumerate(steps[:6]):
        et = step.get("step", "")
        icon, label, color = pipeline_icons.get(et, ("📌", et, "#636e72"))
        with cols[i % 6]:
            st.markdown(f"""
            <div style="text-align:center;padding:12px;background:{color}15;border-radius:8px;border:2px solid {color}40">
                <div style="font-size:24px">{icon}</div>
                <div style="font-size:11px;font-weight:600;color:{color};margin-top:4px">{label}</div>
                <div style="font-size:10px;color:#636e72">{step.get('timestamp','')[:10] if step.get('timestamp') else ''}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("---")

    # Prompt used
    if chain.get("prompt_used"):
        with st.expander("📤 Full Prompt Sent to LLM"):
            st.code(chain["prompt_used"], language="text")

    # LLM output
    if chain.get("llm_output"):
        with st.expander("🤖 Raw LLM Output"):
            st.code(chain["llm_output"], language="text")

    # User edits
    if chain.get("user_edits"):
        with st.expander(f"✏️ User Edits ({len(chain['user_edits'])})"):
            for edit in chain["user_edits"]:
                st.json(edit)

    # Final decision
    if chain.get("final_decision"):
        decision = chain["final_decision"]
        if "approved" in decision.get("decision", ""):
            st.success(f"✅ Final Decision: APPROVED at {decision.get('timestamp', '')[:19]}")
        else:
            st.error(f"❌ Final Decision: REJECTED — {decision.get('comments', '')}")


# ─── Page: Parallel Demo ─────────────────────────────────────────────────────
def page_parallel_demo():
    st.markdown("## ⚡ Parallel SAR Generation Demo")
    st.markdown("Simulate horizontal scaling by generating multiple SARs simultaneously.")

    sample_files = [f for f in os.listdir(DATASET_DIR) if f.endswith(".json")] if os.path.exists(DATASET_DIR) else []

    if not sample_files:
        st.warning("No sample files found.")
        return

    selected_files = st.multiselect(
        "Select cases to process in parallel:",
        sample_files,
        default=sample_files[:3] if len(sample_files) >= 3 else sample_files,
    )

    col1, col2 = st.columns(2)
    with col1:
        num_workers = st.slider("Worker Pool Size", 1, 5, 3)
    with col2:
        mode = st.radio("Mode", ["Async Queue", "Sync Batch"], horizontal=True)

    if st.button("🚀 Launch Parallel Generation", use_container_width=True, type="primary"):
        if not selected_files:
            st.warning("Select at least one case.")
            return

        cases = []
        for fname in selected_files:
            with open(os.path.join(DATASET_DIR, fname)) as f:
                case_data = json.load(f)
                # Modify case_id to avoid conflicts
                case_data["case_id"] = case_data["case_id"] + f"-BATCH-{int(time.time())}"
                cases.append(case_data)

        st.markdown(f"**Launching {len(cases)} parallel SAR generation jobs with {num_workers} workers...**")

        progress_bar = st.progress(0)
        status_container = st.empty()

        if mode == "Sync Batch":
            with st.spinner("Processing all cases in parallel..."):
                start = time.time()
                result, ok = api_post("/batch/generate-sync", json_data={"cases": cases})
                elapsed = time.time() - start

            if ok and result:
                progress_bar.progress(1.0)
                st.success(f"✅ Processed {result.get('processed', 0)} cases in {elapsed:.1f}s")

                for i, r in enumerate(result.get("results", [])):
                    with st.expander(f"📋 Case {i+1}: {r.get('case_id', 'unknown')} — Risk: {r.get('risk_level','?').upper()}"):
                        col_a, col_b, col_c = st.columns(3)
                        col_a.metric("Risk Score", f"{r.get('risk_score', 0)}/100")
                        col_b.metric("Alerts", len(r.get("alerts", [])))
                        col_c.metric("Duration", f"{r.get('duration_ms', 0)}ms")
                        if r.get("narrative"):
                            st.markdown("**SAR Preview:**")
                            st.code(r["narrative"][:400] + "...", language="text")
        else:
            # Async queue mode
            result, ok = api_post("/batch/generate", json_data={"cases": cases})
            if ok and result:
                jobs = result.get("jobs", [])
                st.success(f"✅ {len(jobs)} jobs queued!")

                # Poll for completion
                job_ids = [j["job_id"] for j in jobs]
                completed = set()
                max_polls = 60

                for poll in range(max_polls):
                    time.sleep(2)
                    all_done = True
                    status_lines = []
                    for job in jobs:
                        jid = job["job_id"]
                        status = api_get(f"/batch/jobs/{jid}")
                        if status:
                            s = status.get("status", "queued")
                            emoji = {"queued": "⏳", "processing": "🔄", "completed": "✅", "failed": "❌"}.get(s, "❓")
                            status_lines.append(f"{emoji} **{job['case_id']}**: {s}")
                            if s not in ("completed", "failed"):
                                all_done = False

                    progress_bar.progress(min((poll + 1) / max_polls, 1.0))
                    status_container.markdown("\n".join(status_lines))

                    if all_done:
                        st.success("✅ All jobs completed!")
                        break


# ─── Page: Dashboard ─────────────────────────────────────────────────────────
def page_dashboard():
    st.markdown("## 📊 System Dashboard")

    cases = api_get("/cases") or []
    health = api_get("/health") or {}

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Cases", len(cases))
    col2.metric("Approved SARs", len([c for c in cases if c["status"] == "approved"]))
    col3.metric("Pending Review", len([c for c in cases if c["status"] in ("under_review", "submitted")]))
    col4.metric("RAG Documents", health.get("rag_documents", "N/A"))

    if cases:
        st.markdown("### Risk Distribution")
        risk_counts = {}
        for c in cases:
            rl = c.get("risk_level", "unknown")
            risk_counts[rl] = risk_counts.get(rl, 0) + 1

        df_risk = pd.DataFrame(list(risk_counts.items()), columns=["Risk Level", "Count"])
        st.bar_chart(df_risk.set_index("Risk Level"))

        st.markdown("### Recent Cases")
        df = pd.DataFrame(cases[:10])[["case_id", "customer_name", "risk_level", "risk_score", "status"]]
        st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("### System Health")
    st.json(health)


# ─── Main Router ──────────────────────────────────────────────────────────────
def main():
    if not st.session_state.token:
        show_login()
        return

    page = show_sidebar()

    if page == "📤 Upload Case":
        page_upload()
    elif page == "📋 My Cases":
        page_my_cases()
    elif page == "✏️ Edit SAR":
        page_edit_sar()
    elif page == "🔍 Review Queue":
        page_review_queue()
    elif page == "✅ Approve / Reject":
        page_approve_reject()
    elif page == "🔎 Audit Trail":
        page_audit_trail()
    elif page == "🧠 Reasoning Chain":
        page_reasoning()
    elif page == "⚡ Parallel Demo":
        page_parallel_demo()
    elif page == "📊 Dashboard":
        page_dashboard()


if __name__ == "__main__":
    main()
