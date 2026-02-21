#!/bin/bash
# SAR Narrative Generator — Startup Script
# Run this from the /SAR directory

set -e
echo "🏦 SAR Narrative Generator — Startup"
echo "======================================"

# 1. Check Python
python3 --version || { echo "❌ Python 3 required"; exit 1; }

# 2. Install dependencies
echo ""
echo "📦 Installing Python dependencies..."
pip3 install -r requirements.txt --quiet

# 3. Start Docker services
echo ""
echo "🐳 Starting PostgreSQL and ChromaDB..."
docker-compose up -d
echo "⏳ Waiting for services to be ready..."
sleep 8

# 4. Initialize RAG knowledge base
echo ""
echo "📚 Initializing RAG knowledge base..."
PYTHONPATH=. python3 rag/init_rag.py

# 5. Start FastAPI backend (background)
echo ""
echo "🚀 Starting FastAPI backend on port 8080..."
PYTHONPATH=. python3 -m uvicorn backend.app:app --host 0.0.0.0 --port 8080 --reload &
BACKEND_PID=$!
echo "   Backend PID: $BACKEND_PID"
sleep 4

# 6. Start Streamlit UI
echo ""
echo "🎨 Starting Streamlit UI on port 8501..."
echo ""
echo "======================================"
echo "✅ System Ready!"
echo "   UI:      http://localhost:8501"
echo "   API:     http://localhost:8080"
echo "   API Docs: http://localhost:8080/docs"
echo ""
echo "Demo Credentials:"
echo "   analyst1 / password  → Upload & Edit SARs"
echo "   manager1 / password  → Approve/Reject"
echo "   auditor1 / password  → View Audit Trail"
echo "======================================"
echo ""
PYTHONPATH=. python3 -m streamlit run ui/app.py --server.port 8501 --server.address 0.0.0.0
