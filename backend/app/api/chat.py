"""
CampusOS Chat API — v4.1
========================
Every request:
  1. Pronoun-resolved via M5 ConversationMemory
  2. Idempotency check — same query within 60s returns cached result
  3. Executed by MasterAgent (THINK→PLAN→EXECUTE→REVIEW→UPDATE)
  4. Latency tracked and returned in metadata
  5. Persistent audit trail written (who/what/when/result)
  6. Student memory updated via M2 LearningEngine
"""
import time
import hashlib
import datetime as _dt
from fastapi import APIRouter, Request
from app.schemas.agent_request import ChatRequest
from app.schemas.agent_response import AgentResponse

router = APIRouter()

# ── In-memory idempotency cache ────────────────────────────────────
# Prevents duplicate actions on network retry within same minute
_idempotency_cache: dict = {}


def _idem_key(user_id: str, query: str) -> str:
    minute = str(int(time.time() // 60))
    return hashlib.md5(f"{user_id}:{query.strip().lower()}:{minute}".encode()).hexdigest()


def _write_audit_safe(entry: dict):
    try:
        from app.agents.base_agent import _write_audit
        _write_audit(entry)
    except Exception:
        pass


@router.post("/chat", response_model=AgentResponse)
def chat(request: ChatRequest, req: Request):
    """
    Main chat endpoint — routes to specialist agents via MasterAgent.
    Tracks latency, writes audit trail, updates student memory.
    """
    master     = req.app.state.master_agent
    student_id = request.user_id or ""
    t_start    = time.perf_counter()

    # ── Idempotency — prevent double-submit on retry ───────────────
    idem_key = _idem_key(student_id, request.query)
    if idem_key in _idempotency_cache:
        cached_result = _idempotency_cache[idem_key]
        cached_meta   = dict(cached_result.get("metadata") or {})
        cached_meta["idempotent_replay"] = True
        cached_meta["latency_ms"]        = 0
        return AgentResponse(
            success        = cached_result.get("success", False),
            message        = cached_result.get("message", ""),
            data           = cached_result.get("data"),
            autonomy_trace = cached_result.get("autonomy_trace"),
            metadata       = cached_meta,
        )

    # ── M5: Resolve pronouns ───────────────────────────────────────
    resolved_query = request.query
    conv_mem = getattr(req.app.state, "conversation_memory", None)
    try:
        if conv_mem and student_id:
            resolved_query = conv_mem.resolve_query(student_id, request.query)
    except Exception:
        pass

    # ── Set user context on all agents for audit trail ─────────────
    try:
        master.set_user_context(student_id)
        for agent in master.specialist_agents.values():
            agent.set_user_context(student_id)
    except Exception:
        pass

    # ── Execute through MasterAgent ────────────────────────────────
    result = master.execute({
        "query":              resolved_query,
        "user_id":            student_id,
        "student_name":       request.student_name,
        "student_email":      request.student_email,
        "student_department": request.student_department,
        "student_program":    request.student_program,
        "student_year":       request.student_year,
        "context":            request.context,
    })

    # ── Latency ────────────────────────────────────────────────────
    latency_ms = round((time.perf_counter() - t_start) * 1000)
    meta = result.get("metadata") or {}
    meta["latency_ms"]     = latency_ms
    meta["query_original"] = request.query
    if resolved_query != request.query:
        meta["query_resolved"] = resolved_query
    result["metadata"] = meta

    # ── Audit trail — top-level chat entry ────────────────────────
    _write_audit_safe({
        "timestamp":  _dt.datetime.now().isoformat()[:19],
        "agent":      "MasterAgent",
        "action":     "CHAT_REQUEST",
        "user_id":    student_id,
        "intent":     meta.get("intent", ""),
        "success":    result.get("success", False),
        "latency_ms": latency_ms,
        "details": {
            "query":        request.query[:120],
            "specialist":   meta.get("specialist_agent", ""),
            "multi_agent":  bool(meta.get("actions_count", 0) > 1),
            "self_learned": bool(meta.get("self_learned", False)),
        }
    })

    # ── Cache for idempotency ──────────────────────────────────────
    _idempotency_cache[idem_key] = result
    if len(_idempotency_cache) > 500:
        for k in list(_idempotency_cache.keys())[:100]:
            _idempotency_cache.pop(k, None)

    # ── M2: Learning Engine — update student memory ────────────────
    try:
        le = getattr(req.app.state, "learning_engine", None)
        if le and student_id:
            le.update_after_query(
                student_id = student_id,
                query      = request.query,
                intent     = meta.get("intent", "knowledge_query"),
                success    = result.get("success", False),
                response   = result.get("message", "")[:300],
            )
    except Exception:
        pass

    # ── M5: Save conversation turn ─────────────────────────────────
    try:
        if conv_mem and student_id:
            intent = meta.get("intent", "")
            conv_mem.add(student_id, "user",      request.query,            intent)
            conv_mem.add(student_id, "assistant", result.get("message",""), intent, result.get("data") or {})
    except Exception:
        pass

    return AgentResponse(
        success        = result.get("success", False),
        message        = result.get("message", ""),
        data           = result.get("data"),
        autonomy_trace = result.get("autonomy_trace"),
        metadata       = result.get("metadata"),
    )


@router.post("/feedback")
def submit_feedback(body: dict, req: Request):
    """
    M8: Thumbs up/down feedback.
    3 consistent misroutes → AdaptiveRouter auto-patches routing exception.
    """
    try:
        le = getattr(req.app.state, "learning_engine", None)
        if le:
            le.record_feedback(
                student_id       = body.get("student_id", ""),
                query            = body.get("query", ""),
                intent_used      = body.get("intent_used", ""),
                rating           = int(body.get("rating", 3)),
                correct_intent   = body.get("correct_intent"),
                response_preview = body.get("response_preview"),
            )
        _write_audit_safe({
            "timestamp": _dt.datetime.now().isoformat()[:19],
            "agent":     "FeedbackCollector",
            "action":    "FEEDBACK",
            "user_id":   body.get("student_id", ""),
            "intent":    body.get("intent_used", ""),
            "success":   int(body.get("rating", 3)) >= 4,
            "details":   {
                "rating":     body.get("rating"),
                "correction": body.get("correct_intent"),
            },
        })
        return {"success": True, "message": "Feedback recorded"}
    except Exception as e:
        return {"success": False, "message": str(e)}
