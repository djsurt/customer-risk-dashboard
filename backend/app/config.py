"""Central configuration, loaded from environment / backend/.env."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# --- LLM ---------------------------------------------------------------------
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ENRICH_MODEL = os.getenv("ENRICH_MODEL", "claude-haiku-4-5")
SYNTH_MODEL = os.getenv("SYNTH_MODEL", "claude-sonnet-4-6")

# When false (or no API key present) we fall back to a deterministic, offline
# pipeline so the dashboard still runs end-to-end without network/credentials.
USE_LLM = os.getenv("USE_LLM", "1") not in {"0", "false", "False"} and bool(ANTHROPIC_API_KEY)

# --- Dedup / embeddings ------------------------------------------------------
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
DEDUP_THRESHOLD = float(os.getenv("DEDUP_THRESHOLD", "0.78"))
FASTEMBED_CACHE = str(BACKEND_DIR / ".fastembed_cache")

# --- Storage -----------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'nixo.db'}")

# --- Risk model --------------------------------------------------------------
# Recent-activity window used by engagement signals (days).
ACTIVITY_WINDOW_DAYS = int(os.getenv("ACTIVITY_WINDOW_DAYS", "30"))
