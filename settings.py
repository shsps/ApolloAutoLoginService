from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # app/core/settings.py -> project root


def get_env(name: str, default: str | None = None) -> str:
    val = os.getenv(name, default)
    if val is None:
        raise RuntimeError(f"Missing required env var: {name}")
    return val


BACKEND_BASE_URL = get_env("BACKEND_BASE_URL")
BACKEND_SERVICE_TOKEN = get_env("BACKEND_SERVICE_TOKEN")