from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser
from src.database.connection import check_database_health
from src.services.overview_service import listar_auditoria_acessos, listar_usuarios
from src.ui.components import fmt_data, render_module_header

def render_auditoria_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "🛡️",
        "Autenticação, Controle de Acesso e Auditoria",
        "Rastreabilidade completa de usuários autenticados via Google, histórico de acessos/operações e diagnóstico da persistência relacional.",
    )

    health = check_database_health()
    c1, c2, c3 = st.columns(3)
    c1.metric("Usuário Atual", user.nome, user.email)
    c2.metric("Perfil de Acesso", user.perfil, "Google OAuth" if not user.is_local_dev else "Modo Local Dev")
    c3.metric("SGBD Conectado", health["dialect"].upper(), f"{len(health['tables'])} tabelas ativas")

    tab_logs, tab_users = st.tabs(["📜 Trilha de Auditoria", "👥 Usuários Registrados"])

    with tab_logs:
        logs = listar_auditoria_acessos(limite=150)
        if not logs:
            st.info("Nenhum evento de auditoria registrado ainda.")
        else:
            df_logs = pd.DataFrame(
                [
                    {
                        "ID": l["id"],
                        "Data/Hora": fmt_data(l["criado_em"], com_hora=True),
                        "Evento": l["evento"],
                        "Módulo": l["modulo"],
                        "Usuário": l["usuario_nome"],
                        "E-mail": l["usuario_email"],
                        "Detalhes": l["detalhes"],
                    }
                    for l in logs
                ]
            )
            st.dataframe(df_logs, use_container_width=True, hide_index=True)

    with tab_users:
        usuarios = listar_usuarios()
        df_u = pd.DataFrame(
            [
                {
                    "ID": u["id"],
                    "Nome": u["nome"],
                    "E-mail Google": u["email"],
                    "Perfil": u["perfil"],
                    "Status": "Ativo" if u["ativo"] else "Inativo",
                    "Último Acesso": fmt_data(u["ultimo_acesso"], com_hora=True),
                    "Criado em": fmt_data(u["criado_em"], com_hora=True),
                }
                for u in usuarios
            ]
        )
        st.dataframe(df_u, use_container_width=True, hide_index=True)
