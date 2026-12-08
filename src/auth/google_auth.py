from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import streamlit as st
from sqlalchemy import text

from src.config import APP_NAME, APP_SUBTITLE, is_google_auth_configured, is_local_dev_mode
from src.database.connection import get_connection

@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    email: str
    nome: str
    perfil: str
    picture: Optional[str] = None
    is_local_dev: bool = False

def _sync_user_in_database(email: str, nome: str, evento: str = "LOGIN") -> AuthenticatedUser:
    now = datetime.now(timezone.utc)
    email_norm = email.strip().lower()
    nome_norm = (nome or email_norm.split("@")[0]).strip()

    with get_connection() as conn:
        row = conn.execute(
            text("SELECT id, email, nome, perfil, ativo FROM usuarios WHERE email = :email"),
            {"email": email_norm},
        ).mappings().first()

        if row is None:
            user_id = conn.execute(
                text(
                    "INSERT INTO usuarios (email, nome, perfil, ativo, ultimo_acesso, criado_em, atualizado_em) "
                    "VALUES (:email, :nome, 'GESTOR', TRUE, :now, :now, :now) RETURNING id"
                ),
                {"email": email_norm, "nome": nome_norm, "now": now},
            ).scalar_one()
            perfil = "GESTOR"
        else:
            if not row["ativo"]:
                raise PermissionError(
                    f"Usuário {email_norm} está inativo no sistema. Solicite liberação ao administrador."
                )
            user_id = int(row["id"])
            perfil = str(row["perfil"])
            conn.execute(
                text(
                    "UPDATE usuarios SET nome = :nome, ultimo_acesso = :now, atualizado_em = :now "
                    "WHERE id = :id"
                ),
                {"nome": nome_norm, "now": now, "id": user_id},
            )

        if not st.session_state.get("_login_audited_for") == email_norm:
            conn.execute(
                text(
                    "INSERT INTO auditoria_acessos (usuario_id, usuario_email, evento, modulo, detalhes, criado_em) "
                    "VALUES (:uid, :email, :evento, 'AUTENTICACAO', :detalhes, :now)"
                ),
                {
                    "uid": user_id,
                    "email": email_norm,
                    "evento": evento,
                    "detalhes": "Acesso autenticado ao ERP",
                    "now": now,
                },
            )
            st.session_state["_login_audited_for"] = email_norm

    return AuthenticatedUser(
        id=user_id,
        email=email_norm,
        nome=nome_norm,
        perfil=perfil,
    )

def log_audit_event(usuario: AuthenticatedUser, modulo: str, detalhes: str, evento: str = "OPERACAO") -> None:
    now = datetime.now(timezone.utc)
    try:
        with get_connection() as conn:
            conn.execute(
                text(
                    "INSERT INTO auditoria_acessos (usuario_id, usuario_email, evento, modulo, detalhes, criado_em) "
                    "VALUES (:uid, :email, :evento, :modulo, :detalhes, :now)"
                ),
                {
                    "uid": usuario.id,
                    "email": usuario.email,
                    "evento": evento,
                    "modulo": modulo,
                    "detalhes": detalhes,
                    "now": now,
                },
            )
    except Exception:
        pass

def require_google_auth() -> Optional[AuthenticatedUser]:
    google_ready = is_google_auth_configured()

    if google_ready:
        try:
            if getattr(st.user, "is_logged_in", False):
                email = getattr(st.user, "email", None)
                name = getattr(st.user, "name", None) or email
                picture = getattr(st.user, "picture", None)
                if email:
                    user = _sync_user_in_database(email=email, nome=name)
                    return AuthenticatedUser(
                        id=user.id,
                        email=user.email,
                        nome=user.nome,
                        perfil=user.perfil,
                        picture=picture,
                        is_local_dev=False,
                    )
        except PermissionError as exc:
            st.error(str(exc))
            if st.button("Sair da conta Google", type="secondary"):
                st.session_state.pop("_login_audited_for", None)
                st.logout()
            return None

    if is_local_dev_mode() and st.session_state.get("local_dev_user_email"):
        user = _sync_user_in_database(
            email=st.session_state["local_dev_user_email"],
            nome=st.session_state.get("local_dev_user_name", "Desenvolvedor Local"),
        )
        return AuthenticatedUser(
            id=user.id,
            email=user.email,
            nome=user.nome,
            perfil=user.perfil,
            is_local_dev=True,
        )

    _render_login_screen(google_ready=google_ready)
    return None

def _render_login_screen(google_ready: bool) -> None:
    st.markdown(
        f"""
        <div class="login-hero">
            <div class="login-badge">UFAPE • Sistemas de Informação e Tecnologias • 1ª VA</div>
            <h1>☕ {APP_NAME}</h1>
            <p class="login-subtitle">{APP_SUBTITLE}</p>
            <p class="login-desc">
                Sistema Integrado de Gestão Empresarial contemplando Cadastros, Compras,
                Estoque, Produção/Torra, Vendas e Financeiro com persistência relacional em PostgreSQL (Supabase).
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_l, col_c, col_r = st.columns([1, 1.4, 1])
    with col_c:
        with st.container(border=True):
            st.subheader("🔐 Acesso Autenticado")
            st.caption("A entrada no sistema requer autenticação via conta Google para rastreabilidade das operações.")

            if google_ready:
                if st.button("Entrar com conta Google", type="primary", use_container_width=True):
                    st.login("google")
            else:
                st.warning(
                    "As credenciais Google OAuth (`[auth]` / `[auth.google]`) ainda não foram "
                    "configuradas em `.streamlit/secrets.toml` ou nos Secrets do Streamlit Community Cloud."
                )
                st.caption(
                    "Consulte o arquivo `docs/GUIA_DEPLOY_SUPABASE_CLOUD.md` ou `.streamlit/secrets.toml.example` "
                    "para configurar o Client ID e Client Secret do Google."
                )

            if is_local_dev_mode():
                st.divider()
                st.info("Modo de Desenvolvimento Local ativo (`LOCAL_DEV_MODE=true`).")
                dev_email = st.text_input("E-mail local de teste", value="aluno.dev@ufape.edu.br")
                dev_nome = st.text_input("Nome", value="Aluno Desenvolvedor (Local)")
                if st.button("Entrar em modo local de testes", use_container_width=True):
                    st.session_state["local_dev_user_email"] = dev_email.strip().lower()
                    st.session_state["local_dev_user_name"] = dev_nome.strip()
                    st.rerun()

def perform_logout(user: AuthenticatedUser) -> None:
    log_audit_event(user, "AUTENTICACAO", "Logout realizado pelo usuário", evento="LOGOUT")
    st.session_state.pop("_login_audited_for", None)
    if user.is_local_dev:
        st.session_state.pop("local_dev_user_email", None)
        st.session_state.pop("local_dev_user_name", None)
        st.rerun()
    else:
        st.logout()
