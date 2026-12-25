"""
config.py - settings, read from backend/.env (never hard-coded).

Copy backend/.env.example to backend/.env and fill in your MySQL password and a
random SECRET_KEY. The .env file is listed in .gitignore so secrets stay local.
"""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")


def env_flag(name: str, default: str = "0") -> bool:
    """'1', 'true', 'yes' or 'on' -> True."""
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


class Config:
    # ---- MySQL --------------------------------------------------------------
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "sb_volt")

    # ---- Flask / sessions ---------------------------------------------------
    SECRET_KEY = os.getenv("SECRET_KEY")          # signs the session cookie and CSRF tokens
    SESSION_COOKIE_HTTPONLY = True                # JavaScript cannot read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"               # not sent on cross-site POSTs
    SESSION_COOKIE_SECURE = env_flag("SESSION_COOKIE_SECURE")  # set to 1 when served over HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)  # only used when "Remember me" is ticked
    WTF_CSRF_TIME_LIMIT = None                    # CSRF token lives as long as the session
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024          # refuse request bodies over 1 MB

    DEBUG = env_flag("FLASK_DEBUG")
