"""Central configuration. Every value can be overridden with an environment variable."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

ENGINE_VERSION = "1.0.0"
SEED = int(os.getenv("OORA_SEED", "42"))

DB_URL = os.getenv("OORA_DB_URL", f"sqlite:///{OUTPUTS / 'oora.db'}")

LLM_ENABLED = os.getenv("OORA_LLM", "1") == "1"
LLM_URL = os.getenv("OORA_LLM_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("OORA_LLM_MODEL", "qwen2.5:3b")
LLM_TIMEOUT = int(os.getenv("OORA_LLM_TIMEOUT", "120"))
LLM_CACHE = Path(os.getenv("OORA_LLM_CACHE", str(OUTPUTS / "llm_cache.json")))

TESSERACT_BIN = os.getenv("OORA_TESSERACT", "tesseract")

MAX_DERIVATION_DEPTH = 6
PERIOD_ALIGN_TOLERANCE_YEARS = 2
CONFLICT_REL_TOL = 0.01

NORMS_FILE = ROOT / "config" / "norms.json"
REPORTS = OUTPUTS / "reports"
DATASETS = OUTPUTS / "datasets"
METHODOLOGY_DIR = OUTPUTS / "methodology"
for d in (REPORTS, DATASETS, METHODOLOGY_DIR):
    d.mkdir(parents=True, exist_ok=True)
