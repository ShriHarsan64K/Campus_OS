"""
CampusOS Self-Learning API
===========================
Endpoints for:
  - /learning/stats       — how much the system has learned
  - /learning/pending     — sensitive answers awaiting admin approval
  - /learning/approve     — admin approves a pending answer
  - /learning/search      — trigger manual web search + learn
  - /learning/knowledge   — list all learned Q&A pairs
"""

from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import Optional

router = APIRouter()


@router.get("/learning/stats")
def learning_stats(req: Request):
    """Return learning stats — used by dashboard."""
    try:
        le = getattr(req.app.state, "learning_engine", None)
        sle = getattr(req.app.state, "self_learning_engine", None)
        db = req.app.state.master_agent.db if hasattr(req.app.state, "master_agent") else None

        stats = {}
        if le:
            stats["feedback"] = le.get_stats() if hasattr(le, "get_stats") else {}
        if sle and db:
            stats["self_learning"] = sle.get_stats(db)
        else:
            stats["self_learning"] = {"active": 0, "pending": 0, "top_questions": []}

        return {"success": True, "data": stats}
    except Exception as e:
        return {"success": False, "message": str(e)}


@router.get("/learning/pending")
def get_pending(req: Request):
    """Get answers pending admin review (sensitive data)."""
    try:
        sle = getattr(req.app.state, "self_learning_engine", None)
        db_obj = req.app.state.master_agent.db

        with db_obj.get_session() as session:
            from sqlalchemy import text
            rows = session.execute(text("""
                SELECT id, question, answer, source, created_at
                FROM learned_knowledge WHERE status='pending'
                ORDER BY created_at DESC LIMIT 20
            """)).fetchall()

        pending = [
            {"id": r[0], "question": r[1], "answer": r[2],
             "source": r[3], "created_at": r[4]}
            for r in rows
        ]
        return {"success": True, "data": {"pending": pending, "count": len(pending)}}
    except Exception as e:
        return {"success": False, "message": str(e)}


class ApproveRequest(BaseModel):
    question: str


@router.post("/learning/approve")
def approve_pending(body: ApproveRequest, req: Request):
    """Admin approves a pending answer — saves to FAISS."""
    try:
        sle = getattr(req.app.state, "self_learning_engine", None)
        db_obj  = req.app.state.master_agent.db
        vs      = req.app.state.master_agent.vector_store

        if not sle:
            return {"success": False, "message": "Self-learning engine not running"}

        ok = sle.approve_pending(body.question, db_obj, vs)
        return {
            "success": ok,
            "message": "Approved and added to knowledge base" if ok else "Not found in pending"
        }
    except Exception as e:
        return {"success": False, "message": str(e)}


class SearchRequest(BaseModel):
    query:      str
    student_id: Optional[str] = "admin"


@router.post("/learning/search")
def manual_search(body: SearchRequest, req: Request):
    """Manually trigger web search + learn for a query."""
    try:
        sle    = getattr(req.app.state, "self_learning_engine", None)
        master = req.app.state.master_agent
        db_obj = master.db
        vs     = master.vector_store
        llm    = master.llm_manager

        if not sle:
            return {"success": False, "message": "Self-learning engine not running"}

        result = sle.learn_and_answer(
            query=body.query,
            llm_manager=llm,
            db=db_obj,
            vector_store=vs,
        )
        return {
            "success": result.get("learned", False),
            "data":    result,
            "message": result.get("message", "Search complete"),
        }
    except Exception as e:
        return {"success": False, "message": str(e)}


@router.get("/learning/knowledge")
def list_knowledge(req: Request, limit: int = 20):
    """List all learned Q&A pairs."""
    try:
        db_obj = req.app.state.master_agent.db
        with db_obj.get_session() as session:
            from sqlalchemy import text
            rows = session.execute(text("""
                SELECT question, answer, source, trusted, status, query_count, created_at
                FROM learned_knowledge
                ORDER BY query_count DESC, created_at DESC
                LIMIT :lim
            """), {"lim": limit}).fetchall()

        knowledge = [
            {
                "question":    r[0], "answer":    r[1][:200],
                "source":      r[2], "trusted":   bool(r[3]),
                "status":      r[4], "query_count": r[5],
                "created_at":  r[6],
            }
            for r in rows
        ]
        return {"success": True, "data": {"knowledge": knowledge, "count": len(knowledge)}}
    except Exception as e:
        return {"success": False, "message": str(e), "data": {"knowledge": [], "count": 0}}
