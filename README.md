# 🔍 SARTrace AI — Suspicious Activity Report Narrative Generator

> A fully **local**, **explainable** AI system for generating SAR (Suspicious Activity Report) narratives from financial transaction data — with audit trails, human review, and parallel processing.

---

## 🚀 Overview

SARTrace AI is an end-to-end investigation platform that processes suspicious financial transaction datasets and automatically generates FinCEN-compliant SAR narratives using locally-hosted LLMs (via Ollama). No data ever leaves your infrastructure.

### ✨ Key Features

| Feature | Description |
|---|---|
| 🤖 **Local LLM** | Uses Ollama (`llama3.1:8b`) — fully offline, no API keys needed |
| 📄 **SAR Narrative Generation** | Auto-generates FinCEN-compliant narrative text |
| 🔍 **Rule Engine** | AML rule detection (structuring, layering, smurfing, rapid movement, etc.) |
| 🗂️ **RAG Pipeline** | ChromaDB-powered retrieval for evidence context |
| 🧾 **PDF Report Export** | Professional PDF reports with full evidence maps |
| 🔐 **JWT Authentication** | Role-based access (analyst / supervisor / admin) |
| 📋 **Audit Logging** | Immutable audit trail for every action |
| ⚡ **Parallel Processing** | Worker pool for handling multiple cases concurrently |
| 🖥️ **Streamlit UI** | Interactive case management dashboard |

---

## 🏗️ Architecture

```
SARTrace AI
├── backend/           # FastAPI backend
│   ├── app.py         # Main API (REST endpoints)
│   ├── sar_generator.py   # LLM narrative generation
│   ├── rule_engine.py     # AML detection rules
│   ├── report_generator.py # PDF/HTML report export
│   ├── audit_logger.py    # Immutable audit trail
│   ├── worker_pool.py     # Parallel case processing
│   ├── evidence_mapper.py # Evidence → narrative mapping
│   ├── case_builder.py    # Case construction utilities
│   ├── security.py        # JWT auth & RBAC
│   └── db.py              # PostgreSQL database layer
├── ui/                # Streamlit dashboard (app.py)
├── rag/               # ChromaDB RAG pipeline
├── dataset/           # Sample suspicious transaction cases
├── reports/           # Generated PDF/HTML reports
├── database/          # DB schema & migrations
├── docker-compose.yml # Full stack deployment
├── requirements.txt   # Python dependencies
└── start.sh           # Quick-start script
```

---

## ⚡ Quick Start

### Prerequisites
- Python 3.10+
- Docker & Docker Compose
- [Ollama](https://ollama.ai) with `llama3.1:8b` model

### 1. Clone & Setup

```bash
git clone https://github.com/Anuj2862/SARTrace-AI.git
cd SARTrace-AI

cp .env.example .env
# Edit .env with your settings

pip install -r requirements.txt
```

### 2. Pull the LLM model

```bash
ollama pull llama3.1:8b
```

### 3. Start Infrastructure (PostgreSQL + ChromaDB)

```bash
docker-compose up -d
```

### 4. Launch the System

```bash
bash start.sh
```

This starts:
- **Backend API** → `http://localhost:8080`
- **Streamlit UI** → `http://localhost:8501`

---

## 📦 Sample Datasets

Five pre-built suspicious transaction cases are included in `dataset/`:

| File | Scenario |
|---|---|
| `case_001.json` | Classic structuring / smurfing |
| `case_002.json` | Layering via shell companies |
| `case_003.json` | Rapid fund movement |
| `case_004.json` | Cryptocurrency mixing |
| `case_005.json` | Trade-based money laundering |

---

## 🔐 Default Credentials

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Analyst | `analyst` | `analyst123` |
| Supervisor | `supervisor` | `super123` |

> ⚠️ Change all passwords before any production use.

---

## 🛠️ Tech Stack

- **Backend**: FastAPI + PostgreSQL + SQLAlchemy
- **LLM**: Ollama (`llama3.1:8b`) — runs 100% locally
- **RAG**: ChromaDB + sentence-transformers
- **UI**: Streamlit
- **Reports**: ReportLab (PDF) + Jinja2 (HTML)
- **Auth**: JWT (python-jose)
- **Infra**: Docker Compose

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

> Built for financial compliance teams who need explainable, auditable, and fully local AI-assisted SAR filing.
