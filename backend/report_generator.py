"""
Module 8: Clickable SAR Report Generator
Generates HTML reports with clickable evidence links and PDF export.
"""
import os
import json
from datetime import datetime
from typing import Dict, Any, Optional
from jinja2 import Template

REPORT_DIR = os.path.join(os.path.dirname(__file__), "..", "reports")
os.makedirs(REPORT_DIR, exist_ok=True)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SAR Report — {{ case_id }}</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', Arial, sans-serif; background: #f4f6f9; color: #1a1a2e; }
  .container { max-width: 900px; margin: 30px auto; background: white; border-radius: 12px; box-shadow: 0 4px 24px rgba(0,0,0,0.12); overflow: hidden; }
  .header { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%); color: white; padding: 32px 40px; }
  .header h1 { font-size: 22px; font-weight: 700; letter-spacing: 1px; }
  .header .subtitle { font-size: 13px; opacity: 0.7; margin-top: 6px; }
  .badge { display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; margin-top: 12px; }
  .badge.critical { background: #ff4757; color: white; }
  .badge.high { background: #ff6b35; color: white; }
  .badge.medium { background: #ffa502; color: white; }
  .badge.low { background: #2ed573; color: white; }
  .meta-bar { background: #f8f9fa; border-bottom: 1px solid #e9ecef; padding: 16px 40px; display: flex; gap: 40px; font-size: 13px; }
  .meta-bar .meta-item label { color: #6c757d; font-weight: 600; display: block; font-size: 11px; text-transform: uppercase; }
  .meta-bar .meta-item span { color: #1a1a2e; font-weight: 500; }
  .content { padding: 32px 40px; }
  .section { margin-bottom: 28px; }
  .section h2 { font-size: 14px; font-weight: 700; text-transform: uppercase; letter-spacing: 1px; color: #0f3460; border-bottom: 2px solid #0f3460; padding-bottom: 8px; margin-bottom: 16px; }
  .narrative { line-height: 1.8; font-size: 14px; color: #2d3436; white-space: pre-wrap; }
  .evidence-link { background: #e8f4fd; color: #0f3460; border: 1px solid #bee3f8; border-radius: 4px; padding: 2px 8px; cursor: pointer; font-weight: 600; font-size: 13px; text-decoration: none; transition: all 0.2s; }
  .evidence-link:hover { background: #0f3460; color: white; }
  .alert-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
  .alert-card { border-radius: 8px; padding: 14px; border-left: 4px solid; }
  .alert-card.critical { border-color: #ff4757; background: #fff5f5; }
  .alert-card.high { border-color: #ff6b35; background: #fff8f5; }
  .alert-card.medium { border-color: #ffa502; background: #fffdf0; }
  .alert-card.low { border-color: #2ed573; background: #f0fff4; }
  .alert-card h3 { font-size: 13px; font-weight: 700; margin-bottom: 6px; }
  .alert-card p { font-size: 12px; color: #636e72; line-height: 1.5; }
  .alert-card .txn-ids { margin-top: 8px; font-size: 11px; }
  .txn-table { width: 100%; border-collapse: collapse; font-size: 13px; }
  .txn-table th { background: #0f3460; color: white; padding: 10px 12px; text-align: left; font-size: 11px; text-transform: uppercase; }
  .txn-table td { padding: 10px 12px; border-bottom: 1px solid #e9ecef; }
  .txn-table tr:hover td { background: #f8f9fa; }
  .amount { font-weight: 700; color: #0f3460; }
  .modal-overlay { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 1000; justify-content: center; align-items: center; }
  .modal-overlay.active { display: flex; }
  .modal { background: white; border-radius: 12px; padding: 28px; max-width: 800px; width: 90%; max-height: 80vh; overflow-y: auto; box-shadow: 0 20px 60px rgba(0,0,0,0.3); }
  .modal h3 { font-size: 16px; margin-bottom: 16px; color: #0f3460; }
  .modal-close { float: right; cursor: pointer; font-size: 20px; color: #636e72; background: none; border: none; }
  .footer { background: #f8f9fa; border-top: 1px solid #e9ecef; padding: 20px 40px; font-size: 12px; color: #6c757d; display: flex; justify-content: space-between; }
  .status-badge { display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; }
  .status-badge.approved { background: #d4edda; color: #155724; }
  .status-badge.draft { background: #fff3cd; color: #856404; }
  .status-badge.submitted { background: #cce5ff; color: #004085; }
</style>
</head>
<body>

<div class="container">
  <!-- Header -->
  <div class="header">
    <h1>🏦 SUSPICIOUS ACTIVITY REPORT</h1>
    <div class="subtitle">Financial Intelligence Unit — India (FIU-IND) | PMLA 2002</div>
    <span class="badge {{ risk_level }}">{{ risk_level | upper }} RISK</span>
    <span class="status-badge {{ sar_status }}" style="margin-left:10px">{{ sar_status | upper }}</span>
  </div>

  <!-- Meta Bar -->
  <div class="meta-bar">
    <div class="meta-item"><label>Case ID</label><span>{{ case_id }}</span></div>
    <div class="meta-item"><label>Subject</label><span>{{ customer_name }}</span></div>
    <div class="meta-item"><label>Account</label><span>{{ account_number }}</span></div>
    <div class="meta-item"><label>Generated</label><span>{{ generated_at }}</span></div>
    <div class="meta-item"><label>AML Typology</label><span>{{ aml_typology }}</span></div>
  </div>

  <div class="content">

    <!-- SAR Narrative -->
    <div class="section">
      <h2>📄 SAR Narrative</h2>
      <div class="narrative">{{ narrative_html | safe }}</div>
    </div>

    <!-- Alerts -->
    <div class="section">
      <h2>🚨 Alerts Triggered</h2>
      <div class="alert-grid">
        {% for alert_name, entry in evidence.items() %}
        <div class="alert-card {{ entry.severity }}">
          <h3>{{ alert_name | replace('_', ' ') | title }}</h3>
          <p>{{ entry.description }}</p>
          <div class="txn-ids">
            <strong>Evidence:</strong>
            {% for txn_id in entry.transaction_ids %}
            <a class="evidence-link" onclick="showEvidence('{{ alert_name }}', '{{ txn_id }}')">{{ txn_id }}</a>
            {% endfor %}
          </div>
        </div>
        {% endfor %}
      </div>
    </div>

    <!-- Transaction Table -->
    <div class="section">
      <h2>💳 Transaction History</h2>
      <table class="txn-table">
        <thead>
          <tr>
            <th>Txn ID</th><th>Date</th><th>Type</th><th>Amount</th>
            <th>Counterparty</th><th>Country</th><th>Channel</th><th>Narration</th>
          </tr>
        </thead>
        <tbody>
          {% for txn_id, txn in transaction_index.items() %}
          <tr id="txn-{{ txn_id }}">
            <td><code>{{ txn_id }}</code></td>
            <td>{{ txn.date }}</td>
            <td>{{ txn.type }}</td>
            <td class="amount">₹{{ "{:,.0f}".format(txn.amount) }}</td>
            <td>{{ txn.counterparty }}</td>
            <td>{{ txn.country }}</td>
            <td>{{ txn.channel }}</td>
            <td>{{ txn.narration }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>

  </div>

  <div class="footer">
    <span>Generated by SAR Narrative Generator v1.0 | All processing local</span>
    <span>Case: {{ case_id }} | {{ generated_at }}</span>
  </div>
</div>

<!-- Evidence Modal -->
<div class="modal-overlay" id="evidenceModal">
  <div class="modal">
    <button class="modal-close" onclick="closeModal()">✕</button>
    <h3 id="modalTitle">Evidence Details</h3>
    <div id="modalContent"></div>
  </div>
</div>

<script>
const evidenceData = {{ evidence_json | safe }};
const txnIndex = {{ txn_index_json | safe }};

function showEvidence(alertName, txnId) {
  const entry = evidenceData[alertName];
  const txn = txnIndex[txnId];
  if (!txn) return;

  document.getElementById('modalTitle').textContent = 
    alertName.replace(/_/g, ' ').replace(/\\b\\w/g, l => l.toUpperCase()) + ' — ' + txnId;

  let html = `<table style="width:100%;border-collapse:collapse;font-size:13px;">`;
  html += `<tr style="background:#f8f9fa"><th style="padding:8px;text-align:left">Field</th><th style="padding:8px;text-align:left">Value</th></tr>`;
  for (const [k, v] of Object.entries(txn)) {
    const val = k === 'amount' ? '₹' + Number(v).toLocaleString('en-IN') : v;
    html += `<tr><td style="padding:8px;border-bottom:1px solid #eee;font-weight:600">${k}</td><td style="padding:8px;border-bottom:1px solid #eee">${val}</td></tr>`;
  }
  html += `</table>`;

  if (entry) {
    html += `<div style="margin-top:16px;padding:12px;background:#fff5f5;border-radius:8px;border-left:4px solid #ff4757">
      <strong>Alert:</strong> ${entry.description}
    </div>`;
  }

  document.getElementById('modalContent').innerHTML = html;
  document.getElementById('evidenceModal').classList.add('active');
}

function closeModal() {
  document.getElementById('evidenceModal').classList.remove('active');
}

document.getElementById('evidenceModal').addEventListener('click', function(e) {
  if (e.target === this) closeModal();
});
</script>
</body>
</html>"""


def generate_html_report(
    case_id: str,
    narrative: str,
    investigation_case,
    evidence_map,
    sar_status: str = "draft",
) -> str:
    """Generate a clickable HTML SAR report."""
    # Annotate narrative with clickable transaction links
    narrative_html = _annotate_narrative(narrative, evidence_map)

    evidence_dict = {
        name: {
            "description": entry.description,
            "severity": entry.severity,
            "transaction_ids": entry.transaction_ids,
            "total_amount": entry.total_amount,
        }
        for name, entry in evidence_map.evidence.items()
    }

    template = Template(HTML_TEMPLATE)
    html = template.render(
        case_id=case_id,
        customer_name=investigation_case.customer_name,
        account_number=investigation_case.account_number,
        risk_level=investigation_case.risk_level,
        aml_typology=investigation_case.aml_typology.replace("_", " ").title(),
        sar_status=sar_status,
        generated_at=datetime.utcnow().strftime("%d %b %Y, %H:%M UTC"),
        narrative_html=narrative_html,
        evidence=evidence_dict,
        transaction_index=evidence_map.transaction_index,
        evidence_json=json.dumps(evidence_dict),
        txn_index_json=json.dumps(evidence_map.transaction_index),
    )
    return html


def _annotate_narrative(narrative: str, evidence_map) -> str:
    """Add clickable links to transaction IDs mentioned in the narrative."""
    import re
    result = narrative

    for txn_id in evidence_map.transaction_index.keys():
        # Find which alert this txn belongs to
        alert_name = "unknown"
        for name, entry in evidence_map.evidence.items():
            if txn_id in entry.transaction_ids:
                alert_name = name
                break

        link = f'<a class="evidence-link" onclick="showEvidence(\'{alert_name}\', \'{txn_id}\')">{txn_id}</a>'
        result = result.replace(txn_id, link)

    # Also annotate large amounts
    amount_pattern = r'₹[\d,]+(?:\s+(?:lakh|crore|thousand))?'
    def amount_replacer(m):
        return f'<strong style="color:#0f3460">{m.group()}</strong>'
    result = re.sub(amount_pattern, amount_replacer, result)

    return result


def save_html_report(html: str, case_id: str) -> str:
    """Save HTML report to disk and return path."""
    filename = f"SAR_{case_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.html"
    filepath = os.path.join(REPORT_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    return filepath


def generate_pdf_report(html: str, case_id: str) -> Optional[str]:
    """Convert HTML to PDF using WeasyPrint. Returns path or None if unavailable."""
    try:
        from weasyprint import HTML as WeasyprintHTML
        filename = f"SAR_{case_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
        filepath = os.path.join(REPORT_DIR, filename)
        WeasyprintHTML(string=html).write_pdf(filepath)
        return filepath
    except ImportError:
        return None
    except Exception as e:
        print(f"[PDF] Error generating PDF: {e}")
        return None
