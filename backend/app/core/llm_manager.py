"""
CampusOS LLM Manager — NVIDIA NIM + OpenAI + Groq
===================================================
Priority order:
  1. NVIDIA NIM  (nemotron-nano-8b intent, nemotron-super-49b RAG/default,
                  llama-3.3-70b creative) — optimized inference
  2. OpenAI GPT-4o                              — high quality fallback
  3. Groq Llama 3.3 (4 keys, round-robin)       — free fallback
  4. Mock response                               — last resort

All providers use OpenAI-compatible API so switching is seamless.
"""

from enum import Enum
from typing import Optional, List
from app.config import settings
import time
import logging

logger = logging.getLogger("campusos.llm")


class LLMProvider(Enum):
    NVIDIA = "nvidia"
    OPENAI = "openai"
    GROQ   = "groq"


# ── NIM Model routing by task ──────────────────────────────────────────────────
NIM_MODELS = {
    "intent":    "nvidia/llama-3.1-nemotron-nano-8b-v1",  # fastest — intent classification
    "rag":       "nvidia/llama-3.3-nemotron-super-49b-v1", # NVIDIA best RAG model
    "creative":  "meta/llama-3.3-70b-instruct",           # latest Llama 3.3
    "simple":    "nvidia/llama-3.1-nemotron-nano-8b-v1",  # lightweight, fast
    "default":   "nvidia/llama-3.3-nemotron-super-49b-v1", # balanced speed+quality
    "groq":      None,  # force Groq for self-learning queries
    "classification": "nvidia/llama-3.1-nemotron-nano-8b-v1",
}

NIM_BASE_URL = "https://integrate.api.nvidia.com/v1"


class LLMManager:
    """
    Multi-provider LLM router with NVIDIA NIM as primary.
    Automatically falls back through providers on failure.
    Tracks latency and failure counts per provider.
    """

    def __init__(self):
        self._nim_client    = None
        self._openai_client = None
        self._groq_clients: List[dict] = []
        self._groq_index    = 0
        self._stats = {
            "nvidia": {"calls": 0, "failures": 0, "total_ms": 0},
            "openai": {"calls": 0, "failures": 0, "total_ms": 0},
            "groq":   {"calls": 0, "failures": 0, "total_ms": 0},
        }
        self._init_clients()

    # ── Initialization ─────────────────────────────────────────────────────────

    def _init_clients(self):
        from openai import OpenAI

        # 1. NVIDIA NIM (PRIMARY)
        nvidia_key = getattr(settings, "NVIDIA_API_KEY", None)
        if nvidia_key and nvidia_key.strip():
            try:
                self._nim_client = OpenAI(
                    base_url=NIM_BASE_URL,
                    api_key=nvidia_key.strip(),
                )
                print("✅ NVIDIA NIM client initialized (PRIMARY)")
                print("   Intent  → nvidia/llama-3.1-nemotron-nano-8b-v1")
                print("   RAG     → nvidia/llama-3.3-nemotron-super-49b-v1")
                print("   Creative→ meta/llama-3.3-70b-instruct")
            except Exception as e:
                print(f"⚠️  NVIDIA NIM init failed: {e}")
        else:
            print("⚠️  No NVIDIA_API_KEY — set in .env to enable NIM (get free key at build.nvidia.com)")

        # 2. OpenAI (SECONDARY)
        if getattr(settings, "OPENAI_API_KEY", None) and settings.OPENAI_API_KEY.strip():
            try:
                self._openai_client = OpenAI(api_key=settings.OPENAI_API_KEY.strip())
                label = "SECONDARY" if self._nim_client else "PRIMARY"
                print(f"✅ OpenAI client initialized ({label} — GPT-4o)")
            except Exception as e:
                print(f"⚠️  OpenAI init failed: {e}")

        # 3. Groq (FALLBACK)
        groq_keys = [
            ("GROQ_API_KEY_1", getattr(settings, "GROQ_API_KEY_1", None)),
            ("GROQ_API_KEY_2", getattr(settings, "GROQ_API_KEY_2", None)),
            ("GROQ_API_KEY_3", getattr(settings, "GROQ_API_KEY_3", None)),
            ("GROQ_API_KEY_4", getattr(settings, "GROQ_API_KEY_4", None)),
        ]
        for label, key in groq_keys:
            if key and key.strip():
                try:
                    from groq import Groq
                    self._groq_clients.append({
                        "client": Groq(api_key=key.strip()),
                        "label": label,
                        "failures": 0,
                        "rate_limited_until": 0,
                    })
                    print(f"✅ Groq client initialized ({label}) — fallback")
                except Exception as e:
                    print(f"⚠️  Groq init failed ({label}): {e}")

    # ── Public API ─────────────────────────────────────────────────────────────

    def query(self, prompt: str, provider=None, task_type: str = "default",
              temperature: float = 0.7, max_tokens: int = 500,
              system_prompt: str = None) -> str:
        """
        Query LLM with automatic provider fallback.
        task_type: "intent" | "rag" | "creative" | "simple" | "default"
        """
        # 1. NVIDIA NIM — skip if task_type is "groq" (force Groq)
        if self._nim_client and provider != LLMProvider.OPENAI and task_type != "groq":
            result = self._try_nim(prompt, task_type, temperature, max_tokens, system_prompt)
            if result:
                return result

        # 2. OpenAI
        if self._openai_client:
            result = self._try_openai(prompt, temperature, max_tokens)
            if result:
                return result

        # 3. Groq round-robin
        if self._groq_clients:
            result = self._try_groq_roundrobin(prompt, temperature, max_tokens)
            if result:
                return result

        # 4. Mock
        logger.warning("All LLM providers failed — using mock response")
        return self._mock_response(prompt)

    def get_embedding(self, text: str) -> list:
        """
        Get text embedding.
        Uses NVIDIA NV-EmbedQA if available, else OpenAI text-embedding-3-small.
        """
        # NVIDIA embedding
        if self._nim_client:
            try:
                response = self._nim_client.embeddings.create(
                    input=[text],
                    model="nvidia/nv-embedqa-e5-v5",
                    encoding_format="float",
                    extra_body={"input_type": "query", "truncate": "NONE"},
                )
                return response.data[0].embedding
            except Exception as e:
                logger.warning(f"NVIDIA embedding failed: {e}, trying OpenAI")

        # OpenAI embedding fallback
        if self._openai_client:
            try:
                response = self._openai_client.embeddings.create(
                    model="text-embedding-3-small",
                    input=text,
                )
                return response.data[0].embedding
            except Exception as e:
                logger.warning(f"OpenAI embedding failed: {e}")

        return [0.1] * 1024  # mock embedding

    def rerank(self, query: str, passages: list) -> list:
        """
        Rerank passages using NVIDIA NV-RerankQA.
        Returns passages sorted by relevance (most relevant first).
        Falls back to original order if NIM unavailable.
        """
        if not self._nim_client or not passages:
            return passages

        try:
            import httpx, json as _json
            nvidia_key = getattr(settings, "NVIDIA_API_KEY", "")

            payload = {
                "model": "nvidia/nv-rerankqa-mistral-4b-v3",
                "query": {"text": query},
                "passages": [{"text": p.get("text", str(p))} for p in passages],
            }

            response = httpx.post(
                f"{NIM_BASE_URL}/ranking",
                headers={
                    "Authorization": f"Bearer {nvidia_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=10.0,
            )

            if response.status_code == 200:
                rankings = response.json().get("rankings", [])
                # Sort passages by logit score descending
                scored = sorted(
                    zip(passages, rankings),
                    key=lambda x: x[1].get("logit", 0),
                    reverse=True,
                )
                logger.info(f"NIM reranker: reranked {len(passages)} passages")
                return [p for p, _ in scored]

        except Exception as e:
            logger.warning(f"NIM reranker failed: {e}, using original order")

        return passages

    # ── Provider calls ─────────────────────────────────────────────────────────

    def _try_nim(self, prompt: str, task_type: str, temperature: float, max_tokens: int, system_prompt: str = None) -> Optional[str]:
        model = NIM_MODELS.get(task_type, NIM_MODELS["default"])
        if model is None:
            return None  # Force fallback to Groq for task_type="groq"
        # Use fewer tokens for fast tasks to reduce latency
        fast_tasks = {"intent", "classify", "route", "check"}
        effective_tokens = min(max_tokens, 150) if task_type in fast_tasks else min(max_tokens, 500)
        t0 = time.time()
        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            response = self._nim_client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=effective_tokens,
                timeout=25,  # 25s hard cap — fallback to Groq if NIM is slow
            )
            ms = int((time.time() - t0) * 1000)
            self._stats["nvidia"]["calls"] += 1
            self._stats["nvidia"]["total_ms"] += ms
            logger.debug(f"NIM ({model}) responded in {ms}ms")
            return response.choices[0].message.content.strip()
        except Exception as e:
            self._stats["nvidia"]["failures"] += 1
            logger.warning(f"NIM failed ({model}): {str(e)[:120]}, falling back...")
            return None

    def _try_openai(self, prompt: str, temperature: float, max_tokens: int) -> Optional[str]:
        t0 = time.time()
        try:
            response = self._openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            ms = int((time.time() - t0) * 1000)
            self._stats["openai"]["calls"] += 1
            self._stats["openai"]["total_ms"] += ms
            return response.choices[0].message.content.strip()
        except Exception as e:
            self._stats["openai"]["failures"] += 1
            logger.warning(f"OpenAI failed: {str(e)[:120]}")
            return None

    def _try_groq_roundrobin(self, prompt: str, temperature: float, max_tokens: int = 400) -> Optional[str]:
        num_keys = len(self._groq_clients)
        now = time.time()
        for attempt in range(num_keys):
            idx   = (self._groq_index + attempt) % num_keys
            entry = self._groq_clients[idx]
            if entry["rate_limited_until"] > now:
                continue
            try:
                t0       = time.time()
                response = entry["client"].chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                ms = int((time.time() - t0) * 1000)
                self._stats["groq"]["calls"] += 1
                self._stats["groq"]["total_ms"] += ms
                self._groq_index = (idx + 1) % num_keys
                entry["failures"] = 0
                return response.choices[0].message.content.strip()
            except Exception as e:
                err = str(e)
                if "429" in err or "rate_limit" in err.lower():
                    entry["rate_limited_until"] = now + 60
                    logger.warning(f"{entry['label']} rate limited 60s")
                else:
                    entry["failures"] += 1
                    self._stats["groq"]["failures"] += 1
        return None

    def _mock_response(self, prompt: str) -> str:
        return "I'm having trouble connecting to AI services right now. Please try again in a moment."

    # ── Status & diagnostics ───────────────────────────────────────────────────

    def status(self) -> dict:
        now = time.time()
        groq_status = []
        for entry in self._groq_clients:
            if entry["rate_limited_until"] > now:
                state = f"rate_limited ({int(entry['rate_limited_until'] - now)}s)"
            elif entry["failures"] > 2:
                state = "degraded"
            else:
                state = "healthy"
            groq_status.append({"key": entry["label"], "status": state})

        def avg_ms(provider):
            s = self._stats[provider]
            return round(s["total_ms"] / s["calls"]) if s["calls"] > 0 else 0

        return {
            "primary":         "NVIDIA NIM (Llama 3.1 70B)" if self._nim_client else
                               "OpenAI GPT-4o" if self._openai_client else "unavailable",
            "nvidia_nim":      "available" if self._nim_client else "not configured",
            "openai":          "available" if self._openai_client else "not configured",
            "groq_keys":       groq_status,
            "total_groq_keys": len(self._groq_clients),
            "stats": {
                "nvidia": {**self._stats["nvidia"], "avg_ms": avg_ms("nvidia")},
                "openai": {**self._stats["openai"], "avg_ms": avg_ms("openai")},
                "groq":   {**self._stats["groq"],   "avg_ms": avg_ms("groq")},
            }
        }


llm_manager = LLMManager()
