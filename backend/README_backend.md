# CampusOS Backend

FastAPI-based autonomous multi-agent backend for CampusOS.

## Structure

```
backend/
├── app/
│   ├── agents/          # 7 specialist agents + master orchestrator
│   ├── api/             # FastAPI route handlers
│   ├── core/            # LLM, vector store, scheduler, DB
│   ├── models/          # SQLAlchemy ORM models
│   ├── schemas/         # Pydantic request/response schemas
│   └── utils/           # NLP, notifications, language utils
├── data/
│   ├── scraped/         # srmist_data.json knowledge base
│   ├── generated/       # Generated PDF documents
│   └── faiss_index.pkl  # Cached FAISS index (auto-generated)
├── scripts/
│   └── seed_database.py # Database seeder
├── requirements.txt
├── Dockerfile
└── .env.example
```

## Setup

```bash
python -m venv venv
venv\Scripts\activate      # Windows
pip install -r requirements.txt
cp .env.example .env       # Add your API keys
python scripts/seed_database.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat` | Main chat endpoint |
| GET | `/api/events` | List events |
| POST | `/api/events/register` | Register for event |
| GET | `/api/events/my-registrations` | My registrations |
| DELETE | `/api/events/cancel/{id}` | Cancel registration |
| GET | `/api/lab/equipment` | List equipment |
| POST | `/api/lab/reserve` | Reserve equipment |
| GET | `/api/lab/my-reservations` | My reservations |
| POST | `/api/lab/return` | Return equipment |
| POST | `/api/grievances/submit` | Submit grievance |
| GET | `/api/grievances/my-grievances` | My grievances |
| PATCH | `/api/grievances/resolve/{id}` | Resolve ticket |
| DELETE | `/api/grievances/delete/{id}` | Delete ticket |
| GET | `/api/reminders/list` | List reminders |
| DELETE | `/api/reminders/{id}` | Delete reminder |
| GET | `/api/monitor/analytics` | System analytics |
| GET | `/api/health` | Health check |

## Environment Variables

```env
OPENAI_API_KEY=sk-...
GROQ_API_KEY_1=gsk_...
GROQ_API_KEY_2=gsk_...
GROQ_API_KEY_3=gsk_...
GROQ_API_KEY_4=gsk_...
DATABASE_URL=sqlite:///campusos.db
```

## Agents

- **MasterAgent** — Orchestrates all 7 agents (THINK→PLAN→EXECUTE→REVIEW→UPDATE)
- **StudentSupportAgent** — RAG-based campus Q&A (86 knowledge chunks)
- **EventOperationsAgent** — Event discovery and registration
- **LabAssistanceAgent** — Equipment reservation
- **GrievanceRoutingAgent** — Complaint filing and routing
- **ReminderAgent** — Smart reminders with natural language time parsing
- **DocumentGeneratorAgent** — 10 document templates + PDF export
- **LibraryResearchAgent** — arXiv paper search + study notes
