from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = BASE_DIR / "sql"

load_dotenv(BASE_DIR / ".env", override=False)

def _read_streamlit_secret(section: str, key: str) -> Optional[str]:
    try:
        import streamlit as st

        if section in st.secrets and key in st.secrets[section]:
            val = st.secrets[section][key]
            return str(val).strip() if val is not None else None
    except Exception:
        return None
    return None

def get_database_url() -> str:
    url = (
        os.getenv("DATABASE_URL")
        or _read_streamlit_secret("database", "url")
        or os.getenv("SUPABASE_DB_URL")
    )
    if not url:
        if is_local_dev_mode():
            local_db = BASE_DIR / "local_dev.db"
            return f"sqlite:///{local_db.as_posix()}"
        raise RuntimeError(
            "URL do banco de dados não configurada. Defina `[database] url` em "
            "`.streamlit/secrets.toml` (ou nos Secrets do Streamlit Community Cloud) "
            "ou a variável de ambiente `DATABASE_URL`."
        )

    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url

def is_local_dev_mode() -> bool:
    return os.getenv("LOCAL_DEV_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}

def is_google_auth_configured() -> bool:
    try:
        import streamlit as st

        if "auth" not in st.secrets:
            return False
        auth_sec = st.secrets["auth"]
        if "google" not in auth_sec:
            return False
        g = auth_sec["google"]
        cid = str(g.get("client_id", "")).strip()
        csec = str(g.get("client_secret", "")).strip()
        return bool(cid and csec and "SEU_GOOGLE_CLIENT_ID" not in cid)
    except Exception:
        return False

APP_NAME = "Agreste Grão ERP"
APP_SUBTITLE = "Torrefação & Distribuidora de Café Artesanal"
APP_VERSION = "1.0.0 — 1ª VA"
