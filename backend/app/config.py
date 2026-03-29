import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    ENVIRONMENT  = os.getenv("ENVIRONMENT", "development")
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./campusos.db")

    # ── NVIDIA NIM (PRIMARY LLM + Embeddings + Reranking) ──────────────────
    NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")   # get free key at build.nvidia.com

    # ── OpenAI (SECONDARY) ─────────────────────────────────────────────────
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

    # ── Groq (FALLBACK — 4 keys, round-robin) ─────────────────────────────
    GROQ_API_KEY_1 = os.getenv("GROQ_API_KEY_1", "")
    GROQ_API_KEY_2 = os.getenv("GROQ_API_KEY_2", "")
    GROQ_API_KEY_3 = os.getenv("GROQ_API_KEY_3", "")
    GROQ_API_KEY_4 = os.getenv("GROQ_API_KEY_4", "")
    GROQ_API_KEY   = os.getenv("GROQ_API_KEY_1", "")  # backwards compat

    # ── Rate limits ────────────────────────────────────────────────────────
    NVIDIA_DAILY_LIMIT = int(os.getenv("NVIDIA_DAILY_LIMIT", "10000"))
    OPENAI_DAILY_LIMIT = int(os.getenv("OPENAI_DAILY_LIMIT", "100000"))
    GROQ_DAILY_LIMIT   = int(os.getenv("GROQ_DAILY_LIMIT",   "500000"))

    # ── Frontend ───────────────────────────────────────────────────────────
    FRONTEND_URL   = os.getenv("FRONTEND_URL",   "http://localhost:8080")

    # ── Email / Notifications (P4) ──────────────────────────────────
    DEMO_EMAIL     = os.getenv("DEMO_EMAIL",     "campusos.demo2026@gmail.com")
    GMAIL_USER     = os.getenv("GMAIL_USER",     "")
    GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASS", "")
    SMTP_HOST      = os.getenv("SMTP_HOST",      "smtp.gmail.com")

    # ── Legacy (keep for backwards compatibility) ──────────────────────────
    GEMINI_API_KEY       = os.getenv("GEMINI_API_KEY", "")
    PINECONE_API_KEY     = os.getenv("PINECONE_API_KEY", "")
    PINECONE_ENVIRONMENT = os.getenv("PINECONE_ENVIRONMENT", "")


settings = Settings()
