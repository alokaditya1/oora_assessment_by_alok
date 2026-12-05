"""Open-source LLM client (Ollama; default Qwen2.5-3B-Instruct).

* Structured output only: Ollama `format="json"`, temperature 0, fixed seed.
* Every response is cached on disk (keyed by model + prompt hash), so pipeline reruns are
  reproducible and an evaluator can inspect exactly what the model said.
* If the server is unreachable, callers fall back to deterministic rules and record
  `classified_by="rules"`. The pipeline never blocks on the LLM.
"""
from __future__ import annotations

import hashlib
import json
import threading

import requests

from config.settings import LLM_CACHE, LLM_ENABLED, LLM_MODEL, LLM_TIMEOUT, LLM_URL, SEED

_lock = threading.Lock()
_cache: dict | None = None
_available: bool | None = None
STATS = {"calls": 0, "cache_hits": 0, "failures": 0}


def _load_cache() -> dict:
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(LLM_CACHE.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            _cache = {}
    return _cache


def _save_cache():
    with _lock:
        LLM_CACHE.write_text(json.dumps(_cache, indent=1, ensure_ascii=False))


def available() -> bool:
    global _available
    if not LLM_ENABLED:
        return False
    if _available is None:
        try:
            r = requests.get(f"{LLM_URL}/api/tags", timeout=3)
            names = [m["name"] for m in r.json().get("models", [])]
            _available = any(n.startswith(LLM_MODEL.split(":")[0]) for n in names)
        except Exception:
            _available = False
    return _available


def chat_json(system: str, user: str, max_tokens: int = 1500) -> dict | None:
    """Return parsed JSON object or None (unavailable / invalid JSON)."""
    cache = _load_cache()
    key = hashlib.sha256(f"{LLM_MODEL}\n{system}\n{user}".encode()).hexdigest()
    if key in cache:
        STATS["cache_hits"] += 1
        return cache[key]["response"]
    if not available():
        return None
    STATS["calls"] += 1
    try:
        r = requests.post(f"{LLM_URL}/api/chat", timeout=LLM_TIMEOUT, json={
            "model": LLM_MODEL, "stream": False, "format": "json",
            "options": {"temperature": 0, "seed": SEED, "num_predict": max_tokens, "num_ctx": 4096},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        })
        content = r.json()["message"]["content"]
        parsed = json.loads(content)
    except Exception:
        STATS["failures"] += 1
        return None
    cache[key] = {"model": LLM_MODEL, "system": system[:200], "user": user, "response": parsed}
    _save_cache()
    return parsed
