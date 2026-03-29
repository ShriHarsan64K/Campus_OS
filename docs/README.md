# 🎓 CampusOS v4.1 — Autonomous Multi-Agent Campus AI

> **StudAI Foundry 2026 · SRMIST Kattankulathur**
> Track 1: Autonomous Campus & Community Systems

[![FastAPI](https://img.shields.io/badge/FastAPI-0.109-green)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-blue)](https://react.dev)
[![NVIDIA NIM](https://img.shields.io/badge/LLM-NVIDIA%20NIM-76b900)](https://build.nvidia.com)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## 🧠 What is CampusOS?

CampusOS is a fully autonomous multi-agent AI system that replaces the fragmented campus experience at SRMIST. Students interact in natural language — the system **thinks, plans, executes, reviews, and self-corrects** autonomously across 8 specialist agents.

Instead of navigating 6+ portals, students just say:
> *"Register me for the AI/ML Bootcamp, remind me 2 days before, and find research papers on machine learning"*

CampusOS handles all 3 actions simultaneously with a full autonomy trace visible in the UI.

---

## ⚡ Autonomy Loop

```
Student Query (natural language / Hindi / Tamil)
        ↓
🧠 THINK   — NIM Nemotron Nano 8B intent classifier
        ↓
📋 PLAN    — TaskPlanner builds ordered execution steps
        ↓
⚡ EXECUTE — 8 specialist agents with retry logic (max 2 retries)
        ↓
✅ REVIEW  — Deep validation per intent (DB verification, time checks)
        ↓
🔄 UPDATE  — Self-correction + dynamic replanning on failure
```

---

## 🤖 8 Specialist Agents

| Agent | Handles | Tool |
|-------|---------|------|
| 🎓 StudentSupportAgent | Campus Q&A, hostel, rules, self-learning cache | FAISS RAG + SQLite cache |
| 🎫 EventOperationsAgent | Event discovery + registration + cancellation | SQLite DB |
| 🔬 LabAssistanceAgent | Equipment reservation + return + fuzzy aliases | SQLite DB |
| 📋 GrievanceRoutingAgent | Complaint filing + routing + escalation | SQLite DB |
| ⏰ ReminderAgent | Smart reminders with AM/PM parsing | APScheduler |
| 📄 DocumentGeneratorAgent | 10 templates + auto-extraction + download | HTML generator |
| 📚 LibraryResearchAgent | arXiv papers + study notes + book renewal | arXiv API + FAISS |
| 🎯 GoalAgent | Placement/research/CGPA goals + 5-step plans | SQLite DB |

---

## 🏗️ Architecture

```
frontend/          React + Vite + TypeScript + Tailwind (port 8080)
backend/
  app/
    agents/        8 specialist agents + master orchestrator
    api/           FastAPI REST endpoints (25+)
    core/          LLM manager, FAISS, APScheduler, campus monitor
                   self-learning engine, conversation memory
                   autonomy scorer, campus pulse, srmist adapter
    models/        SQLAlchemy models
  data/
    scraped/       srmist_data.json (80+ chunk knowledge base)
    generated/     Generated HTML documents
    faiss_index.pkl
  logs/
    audit.jsonl    Persistent audit trail
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + Vite + TypeScript + Tailwind + shadcn/ui |
| Backend | FastAPI + Python 3.11 |
| LLM Primary | NVIDIA NIM — Nemotron Nano 8B (intent) + Super 49B (RAG) |
| LLM Fallback | Groq Llama 3.3 (4 keys, round-robin) |
| LLM Secondary | OpenAI GPT-4o |
| Vector Store | FAISS + sentence-transformers |
| Database | SQLite (SQLAlchemy ORM) |
| Scheduler | APScheduler (IST timezone) |
| Research | arXiv API + Semantic Scholar fallback |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- NVIDIA NIM API key
- Groq API keys (4 recommended)
- OpenAI API key (fallback)

### Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt

# Seed database
python seed_database.py

# Copy srmist_data.json to correct path
mkdir data\scraped
copy srmist_data.json data\scraped\srmist_data.json

# Build FAISS index
python build_faiss.py

# Start backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
# Runs at http://localhost:8080
```

### ✅ Ready when you see:
```
✅ All 8 specialist agents registered (v4.1)
✅ M4: Campus Monitor started (proactive alerts, 7 check types)
✅ M5: Conversation Memory active (pronoun resolution)
🤖 Primary: NVIDIA NIM (Nemotron Super 49B)
```

---

## 🔧 Environment Variables

```env
# backend/.env
NIM_API_KEY=nvapi-...
OPENAI_API_KEY=sk-...
GROQ_API_KEY_1=gsk_...
GROQ_API_KEY_2=gsk_...
GROQ_API_KEY_3=gsk_...
GROQ_API_KEY_4=gsk_...
DATABASE_URL=sqlite:///campusos.db
SRMIST_LIVE=false   # set true for live portal integration
```

---

## 👥 Demo Accounts

| Name | Register Number | Department |
|------|----------------|------------|
| Shri Harsan | RA2512052010001 | Computing Technologies |
| Divya | RA2512052010002 | Data Science & Business Systems |
| Rohith | RA2512052010003 | Computing Technologies |
| Ishitha | RA2512052010004 | Computing Technologies |

---

## 📊 Autonomy Modules (M1–M9)

| Module | Status | Purpose |
|--------|--------|---------|
| M1 | ✅ | Master Agent orchestration |
| M2 | ✅ | Learning Engine — student memory |
| M3 | ✅ | Smart Recommender — event suggestions |
| M4 | ✅ | Campus Monitor — 7 proactive alert types |
| M5 | ✅ | Conversation Memory — pronoun resolution |
| M6 | ✅ | Knowledge Gap Tracker |
| M7 | ✅ | Autonomy Scorer — live metrics |
| M8 | ✅ | Conflict Detector |
| M9 | ✅ | Campus Pulse — 30-min state refresh |

---

## 👥 Team

| Member | Role |
|--------|------|
| Shri Harsan | Team Lead + AI Architecture |
| Divya | AI/ML + Agent Design |
| Rohith | Backend + Database |
| Ishitha | Frontend + UI/UX |

---

## 🏆 Competition

- **Event**: StudAI Foundry 2026 @ SRMIST
- **Track**: Track 1 — Autonomous Campus & Community Systems
- **Prize**: ₹1,00,000
