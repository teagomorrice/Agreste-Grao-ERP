from __future__ import annotations

import os
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

def test_streamlit_todas_as_paginas_renderizam_sem_erro(tmp_path, monkeypatch):
    db_file = tmp_path / "ui_smoke.db"
    monkeypatch.setenv("LOCAL_DEV_MODE", "true")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")

    from src.database.connection import set_engine

    set_engine(None)

    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception, f"Erro na tela de login: {at.exception}"

    btn_local = next(b for b in at.button if "local" in b.label.lower())
    btn_local.click().run()
    assert not at.exception, f"Erro após login (Visão Operacional): {at.exception}"

    modulos = [
        "🏠 Visão Operacional",
        "🗂️ Cadastros",
        "🛒 Compras",
        "📦 Estoque",
        "🔥 Operacional (Torra)",
        "💰 Vendas",
        "🏦 Financeiro",
        "🛡️ Auditoria & Acessos",
    ]
    for mod in modulos:
        at.sidebar.radio[0].set_value(mod).run()
        assert not at.exception, f"Erro ao renderizar módulo '{mod}': {at.exception}"

    set_engine(None)
