"""Reads settings from the environment (.env file locally, docker-compose in containers)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
# utf-8-sig so a file saved by Notepad with a BOM still parses.
load_dotenv(ROOT / ".env", encoding="utf-8-sig")

POSTGRES_DSN = os.getenv("POSTGRES_DSN", "postgresql://agent:agent_pw@localhost:5432/repair")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "repair_agent")
# gemini-2.5-flash has been retired; 3.5-flash-lite is fast and on the free tier.
GEMINI_MODEL = os.getenv("GEMINI_MODEL_OVERRIDE", "gemini-3.5-flash-lite")
# Calibrated with scripts/calibrate_rag.py: answerable questions scored 0.50-1.00 and unanswerable
# ones 0.35-0.53, so the score gate sits at 0.50 and the LLM NOT_FOUND check does the fine work.
RAG_MIN_SCORE = float(os.getenv("RAG_MIN_SCORE_OVERRIDE", "0.50"))

# Google's client reads GOOGLE_API_KEY itself; strip stray spaces from a hand-edited .env.
if os.getenv("GOOGLE_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = os.environ["GOOGLE_API_KEY"].strip()
