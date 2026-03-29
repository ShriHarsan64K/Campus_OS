# CampusOS v4.1 — Deployment Guide

---

## Local Development (Demo Day)

```bash
# Terminal 1 — Backend
cd D:\Campus_OS\backend
venv\Scripts\activate
python seed_database.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2 — Frontend
cd D:\Campus_OS\frontend
npm run dev
# http://localhost:8080
```

---

## First-Time Setup

```bash
cd backend

# 1. Install dependencies
pip install -r requirements.txt

# 2. Place srmist_data.json in correct path
mkdir data\scraped
copy srmist_data.json data\scraped\srmist_data.json

# 3. Build FAISS index (run once after any srmist_data.json change)
python build_faiss.py

# 4. Seed database
python seed_database.py
# Seeds: 4 students, 15 events, 15 lab equipment items, document templates

# 5. Create logs directory (auto-created on startup)
mkdir logs
```

---

## Environment Variables

Create `backend/.env`:
```env
NIM_API_KEY=nvapi-...
OPENAI_API_KEY=sk-...
GROQ_API_KEY_1=gsk_...
GROQ_API_KEY_2=gsk_...
GROQ_API_KEY_3=gsk_...
GROQ_API_KEY_4=gsk_...
DATABASE_URL=sqlite:///campusos.db
SRMIST_LIVE=false
```

Set `SRMIST_LIVE=true` to connect to live SRMIST portal (requires institutional SSO access).

---

## Reset for Fresh Demo

```powershell
# Windows
Remove-Item D:\Campus_OS\backend\campusos.db -Force
Remove-Item D:\Campus_OS\backend\data\faiss_index.pkl -Force
cd D:\Campus_OS\backend
python seed_database.py
python build_faiss.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## Docker (Production)

```bash
cp .env.example .env
# Edit .env with API keys
docker-compose up --build
# Frontend: http://localhost:8080
# Backend:  http://localhost:8000
# API Docs: http://localhost:8000/docs
```

---

## Verify Startup

**✅ Full healthy startup output:**
```
🚀 Starting CampusOS v4.1...
✅ Database tables ready
✅ All 8 specialist agents registered (v4.1)
✅ M2: Learning Engine + Student Memory active
✅ M5: Conversation Memory active (pronoun resolution)
✅ M4: Campus Monitor started (proactive alerts, 7 check types)
✅ M9: Campus Pulse started (live state refresh every 30 min)
✅ M7: Autonomy Scorer wired up
✅ Self-Learning Engine (SQLite + FAISS + web search)
✅ SRMIST Adapter initialised (DEMO (SQLite))
✅ Audit log directory ready (logs/audit.jsonl)
✅ M1-M9 autonomy modules loaded
🤖 Primary: NVIDIA NIM (Nemotron Super 49B) | Fallback: OpenAI GPT-4o + Groq Llama 3.3
```

**⚠️ Warning to ignore:**
```
⚠️  srmist_data.json not found — exam auto-reminders disabled
```
Fix: `copy srmist_data.json data\scraped\srmist_data.json`

---

## Generate Demo Alerts (for Demo Video)

Open in browser:
```
http://localhost:8000/api/alerts/generate?student_id=RA2512052010001
```

Returns 3 alerts. Refresh Dashboard — alerts appear automatically.

---

## Key URLs

| Service | URL |
|---------|-----|
| Frontend | http://localhost:8080 |
| Dashboard | http://localhost:8080/dashboard |
| Analytics | http://localhost:8080/analytics |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Health | http://localhost:8000/api/health |
| Alerts Generate | http://localhost:8000/api/alerts/generate?student_id=RA2512052010001 |
| Audit Trail | http://localhost:8000/api/monitor/audit/recent |
| Latency Budget | http://localhost:8000/api/monitor/latency |
| Integration Contract | http://localhost:8000/api/monitor/integration |

---

## Production Notes

- FAISS index auto-builds on first startup if `faiss_index.pkl` missing (~30 seconds)
- Cached to `data/faiss_index.pkl` for subsequent restarts
- SQLite DB created automatically on first run
- Generated documents saved to `data/generated/`
- Audit logs at `logs/audit.jsonl` — rotate weekly in production
- APScheduler campus monitor runs every 6 hours automatically after startup
