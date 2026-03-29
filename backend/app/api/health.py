from fastapi import APIRouter, Request
from datetime import datetime

router = APIRouter()


@router.get("/health")
def health_check(req: Request):
    vs_mode = "unknown"
    try:
        from app.core.vector_store import vector_store
        vs_mode = vector_store._mode if hasattr(vector_store, "_mode") else "unknown"
    except Exception:
        pass

    nim_status = "not_configured"
    try:
        from app.core.nim_classifier import nim_classifier
        nim_status = "active" if nim_classifier._llm_manager else "not_configured"
    except Exception:
        pass

    return {
        "status":    "healthy",
        "timestamp": datetime.now().isoformat(),
        "version":   "4.0.0",
        "services": {
            "api":             "online",
            "database":        "online",
            "vector_store":    vs_mode,
            "nim_classifier":  nim_status,
            "learning_engine": "active",
            "campus_monitor":  "active",
        }
    }
