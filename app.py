from __future__ import annotations

import streamlit as st

from src.auth.google_auth import perform_logout, require_google_auth
from src.config import APP_NAME, APP_SUBTITLE, APP_VERSION, is_local_dev_mode
from src.database.connection import check_database_health
from src.database.migrations import apply_schema, apply_seed_demo
from src.ui.pages.auditoria import render_auditoria_page
from src.ui.pages.cadastros import render_cadastros_page
from src.ui.pages.compras import render_compras_page
from src.ui.pages.estoque import render_estoque_page
from src.ui.pages.financeiro import render_financeiro_page
from src.ui.pages.home import render_home_page
from src.ui.pages.operacional import render_operacional_page
from src.ui.pages.vendas import render_vendas_page
from src.ui.styles import inject_custom_css

st.set_page_config(
    page_title=APP_NAME,
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()

def _bootstrap_database() -> bool:
    try:
        health = check_database_health()
        if not health["schema_ready"]:
            apply_schema()
            apply_seed_demo()
        return True
    except Exception as exc:
        st.error("Não foi possível conectar ao banco de dados configurado.")
        st.exception(exc)
        st.info(
            "Verifique se `[database] url` está configurada corretamente nos Secrets do Streamlit "
            "Community Cloud (usando o Session Pooler do Supabase) e se o banco está acessível."
        )
        return False

def main() -> None:
    if not _bootstrap_database():
        st.stop()

    user = require_google_auth()
    if user is None:
        st.stop()

    with st.sidebar:
        st.markdown(
            f"""
            <div class="sidebar-brand">
                <h3>☕ {APP_NAME}</h3>
                <small>{APP_SUBTITLE}</small>
            </div>
            <div class="user-card">
                <div class="user-name">{user.nome}</div>
                <div class="user-email">{user.email}</div>
                <span class="user-role">{user.perfil}{' • LOCAL DEV' if user.is_local_dev else ' • GOOGLE'}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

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
        escolha = st.radio("Módulos do Sistema", modulos, label_visibility="collapsed")

        st.divider()
        st.caption(f"Versão: {APP_VERSION}")
        if is_local_dev_mode():
            st.caption("Ambiente: Desenvolvimento Local")
        if st.button("🚪 Sair", use_container_width=True):
            perform_logout(user)

    if escolha == "🏠 Visão Operacional":
        render_home_page(user)
    elif escolha == "🗂️ Cadastros":
        render_cadastros_page(user)
    elif escolha == "🛒 Compras":
        render_compras_page(user)
    elif escolha == "📦 Estoque":
        render_estoque_page(user)
    elif escolha == "🔥 Operacional (Torra)":
        render_operacional_page(user)
    elif escolha == "💰 Vendas":
        render_vendas_page(user)
    elif escolha == "🏦 Financeiro":
        render_financeiro_page(user)
    elif escolha == "🛡️ Auditoria & Acessos":
        render_auditoria_page(user)

if __name__ == "__main__":
    main()
