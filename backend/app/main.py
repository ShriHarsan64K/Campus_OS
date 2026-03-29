from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import db
from app.core.llm_manager import llm_manager
from app.core.vector_store import vector_store
from app.core.scheduler import load_pending_reminders, shutdown_scheduler

from app.agents.master_agent import MasterAgent
from app.agents.student_support import StudentSupportAgent
from app.agents.event_operations import EventOperationsAgent
from app.agents.lab_assistance import LabAssistanceAgent
from app.agents.grievance_routing import GrievanceRoutingAgent
from app.agents.reminder_agent import ReminderAgent
from app.agents.document_generator import DocumentGeneratorAgent
from app.agents.library_research import LibraryResearchAgent
from app.agents.goal_agent import GoalAgent

from app.api import chat, events, health, students
from app.api import lab, grievances, reminders, documents, monitor
from app.api import learning_api, audit, alerts  # ✅ alerts added

app = FastAPI(
    title="CampusOS API",
    description="Autonomous Multi-Agent System for Campus Operations - StudAI Foundry 2026",
    version="4.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8080",
        "http://localhost:8081",
        "https://campusos.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    print("🚀 Starting CampusOS v4.1...")

    # ── Database ───────────────────────────────────────────────────
    db.create_tables()
    print("✅ Database tables ready")

    # ── Master Agent + all 8 specialist agents ─────────────────────
    master = MasterAgent(llm_manager=llm_manager, db=db, vector_store=vector_store)
    master.register_agent(StudentSupportAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))
    master.register_agent(EventOperationsAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))
    master.register_agent(LabAssistanceAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))
    master.register_agent(GrievanceRoutingAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))
    master.register_agent(ReminderAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))
    master.register_agent(DocumentGeneratorAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))
    master.register_agent(LibraryResearchAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))
    master.register_agent(GoalAgent(llm_manager=llm_manager, db=db, vector_store=vector_store))

    app.state.master_agent = master
    print("✅ All 8 specialist agents registered (v4.1)")

    # ── Autonomy Modules ───────────────────────────────────────────
    try:
        from app.core.learning_engine import learning_engine
        learning_engine._db          = db
        learning_engine._llm_manager = llm_manager
        learning_engine.memory._db   = db
        learning_engine.feedback._db = db
        learning_engine.router._db   = db
        learning_engine.startup()          # load routing exceptions from DB
        app.state.learning_engine = learning_engine
        print("✅ M2: Learning Engine + Student Memory active")
    except Exception as e:
        print(f"⚠️  Learning engine failed: {e}")

    try:
        from app.core.conversation_memory import conversation_memory
        app.state.conversation_memory = conversation_memory
        print("✅ M5: Conversation Memory active (pronoun resolution)")
    except Exception as e:
        print(f"⚠️  Conversation memory failed: {e}")

    try:
        from app.core.campus_monitor import campus_monitor
        campus_monitor.start()             # ← APScheduler, fires every 6h
        app.state.campus_monitor = campus_monitor
        print("✅ M4: Campus Monitor started (proactive alerts, 7 check types)")
    except Exception as e:
        print(f"⚠️  Campus Monitor failed: {e}")

    try:
        from app.core.campus_pulse import campus_pulse
        campus_pulse.start()
        app.state.campus_pulse = campus_pulse
        print("✅ M9: Campus Pulse started (live state refresh every 30 min)")
    except Exception as e:
        print(f"⚠️  Campus Pulse failed: {e}")

    try:
        from app.core.autonomy_scorer import autonomy_scorer
        from app.core.learning_engine import learning_engine as _le
        from app.core.campus_monitor  import campus_monitor  as _cm
        autonomy_scorer.setup(db=db, learning_engine=_le, campus_monitor=_cm)
        app.state.autonomy_scorer = autonomy_scorer
        print("✅ M7: Autonomy Scorer wired up")
    except Exception as e:
        print(f"⚠️  Autonomy Scorer failed: {e}")

    try:
        from app.core.grievance_escalator   import grievance_escalator
        from app.core.conflict_detector     import conflict_detector
        from app.core.knowledge_gap_tracker import knowledge_gap_tracker
        from app.core.self_learning_engine  import self_learning_engine
        app.state.self_learning_engine = self_learning_engine
        print("✅ U1-U6 upgrade modules loaded")
        print("✅ Self-Learning Engine (SQLite + FAISS + web search)")
    except Exception as e:
        print(f"⚠️  Some upgrade modules failed: {e}")

    # ── SRMIST Integration Adapter ─────────────────────────────────
    try:
        from app.core.srmist_adapter import srmist_adapter, LIVE_MODE
        app.state.srmist_adapter = srmist_adapter
        mode = "LIVE (portal)" if LIVE_MODE else "DEMO (SQLite)"
        print(f"✅ SRMIST Adapter initialised ({mode})")
    except Exception as e:
        print(f"⚠️  SRMIST Adapter failed: {e}")

    # ── Ensure audit log directory exists ──────────────────────────
    try:
        from pathlib import Path
        Path("logs").mkdir(exist_ok=True)
        print("✅ Audit log directory ready (logs/audit.jsonl)")
    except Exception:
        pass

    print("✅ M1-M9 autonomy modules loaded")

    # ── LLM Status ─────────────────────────────────────────────────
    status = llm_manager.status()
    if status.get("nvidia_nim") == "available":
        primary = "NVIDIA NIM (Nemotron Super 49B)"
        fallback = "OpenAI GPT-4o + Groq Llama 3.3"
    elif status.get("openai") == "available":
        primary = "OpenAI GPT-4o"
        fallback = "Groq Llama 3.3"
    else:
        primary = "Groq Llama 3.3"
        fallback = "Mock"
    print(f"🤖 Primary: {primary} | Fallback: {fallback}")

    # ── Scheduler — reload pending reminders from DB ───────────────
    load_pending_reminders()


@app.on_event("shutdown")
def shutdown():
    shutdown_scheduler()
    print("👋 CampusOS shutdown complete")


@app.get("/")
def root():
    return {
        "message": "CampusOS v4.1 API — Autonomous Multi-Agent | StudAI Foundry 2026",
        "status": "running",
        "version": "4.1.0",
        "team": ["Shri Harsan", "Divya", "Rohith", "Ishitha"],
        "agents": [
            "StudentSupportAgent",
            "EventOperationsAgent",
            "LabAssistanceAgent",
            "GrievanceRoutingAgent",
            "ReminderAgent",
            "DocumentGeneratorAgent",
            "LibraryResearchAgent",
            "GoalAgent",
        ],
        "llm_status": llm_manager.status(),
    }


# ── Routers ────────────────────────────────────────────────────────
app.include_router(health.router,       prefix="/api", tags=["health"])
app.include_router(chat.router,         prefix="/api", tags=["chat"])
app.include_router(students.router,     prefix="/api", tags=["students"])
app.include_router(events.router,       prefix="/api", tags=["events"])
app.include_router(lab.router,          prefix="/api", tags=["lab"])
app.include_router(grievances.router,   prefix="/api", tags=["grievances"])
app.include_router(reminders.router,    prefix="/api", tags=["reminders"])
app.include_router(documents.router,    prefix="/api", tags=["documents"])
app.include_router(monitor.router,      prefix="/api", tags=["monitoring"])
app.include_router(learning_api.router, prefix="/api", tags=["learning"])
app.include_router(audit.router,        prefix="/api", tags=["audit"])
app.include_router(alerts.router,       prefix="/api", tags=["alerts"])  # ✅ M4 proactive alerts + recommendations


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)