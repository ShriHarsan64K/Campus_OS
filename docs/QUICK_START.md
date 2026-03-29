# CampusOS v4.1 — Quick Start

Get CampusOS running in 5 minutes.

---

## Prerequisites

```bash
python --version   # Must be 3.11+
node --version     # Must be 18+
```

---

## 1. Environment Setup

```bash
cd backend
cp .env.example .env
```

Add your API keys to `.env`:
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

---

## 2. Backend Setup

```bash
cd backend

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate

pip install -r requirements.txt

# Seed database with demo data
python seed_database.py

# Place srmist_data.json in correct path
mkdir data\scraped                             # Windows
copy srmist_data.json data\scraped\            # Windows

# Build FAISS index
python build_faiss.py

# Start backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**✅ Ready when you see:**
```
✅ All 8 specialist agents registered (v4.1)
✅ M4: Campus Monitor started (proactive alerts, 7 check types)
✅ M5: Conversation Memory active (pronoun resolution)
🤖 Primary: NVIDIA NIM (Nemotron Super 49B)
INFO: Application startup complete.
```

---

## 3. Frontend Setup

Open a **new terminal**:
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:8080**

---

## 4. Login

Enter register number: `RA2512052010001` (Shri Harsan, Year 3, CGPA 9.2)

---

## 5. Verify Everything Works

Type these in chat one by one:

```
register me for the AI/ML Bootcamp 2026
```
→ Registered. Confirmation sent. EVT-2026-XXXXXX

```
wifi not working in hostel d
```
→ GRV-2026-XXXX ticket created. IT Help Desk notified.

```
remind me about it 2 days before
```
→ M5 badge shows: resolved "it" → "AI/ML Bootcamp 2026". Reminder set.

```
find research papers on machine learning
```
→ 7 arXiv papers, 2020–2025. All clickable.

```
generate study notes on deep learning
```
→ Full SRMIST exam-ready study notes generated.

```
generate me bonafide for IIT Kanpur summer internship
```
→ Bonafide certificate. Purpose: IIT Kanpur Summer Internship. Download ready.

```
how do i renew a library book at srmist
```
→ Answered from FAISS. Cached to self-learning.

```
library book renewal
```
→ Instant — served from self-learning cache. No LLM call.

```
i want to get placed this year
```
→ Goal set. 5-step placement plan created.

**All working = system fully operational ✅**

---

## Demo Day Commands

**Terminal 1 (Backend):**
```bash
cd D:\Campus_OS\backend
venv\Scripts\activate
python seed_database.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 (Frontend):**
```bash
cd D:\Campus_OS\frontend
npm run dev
```

---

## Reset for Fresh Demo

```powershell
# Delete DB and rebuild
Remove-Item D:\Campus_OS\backend\campusos.db -Force
cd D:\Campus_OS\backend
python seed_database.py
```

---

## Key URLs

| Service | URL |
|---------|-----|
| Frontend | http://localhost:8080 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Dashboard | http://localhost:8080/dashboard |
| Analytics | http://localhost:8080/analytics |
| Health | http://localhost:8000/api/health |
| Generate Alerts | http://localhost:8000/api/alerts/generate?student_id=RA2512052010001 |
