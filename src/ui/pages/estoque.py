from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser, log_audit_event
from src.services import cadastros_service as cad_svc
from src.services import estoque_service as est_svc
from src.services.exceptions import RegraNegocioError
from src.ui.components import fmt_brl, fmt_data, fmt_qtd, render_module_header

def render_estoque_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "📦",
        "Módulo de Estoque",
        "Controle de saldo, localização física, custo médio ponderado, alertas de reposição e histórico imutável de movimentações integradas.",
    )

    tab_pos, tab_mov, tab_aj = st.tabs(
        ["📊 Posição & Alertas", "📜 Extrato de Movimentações", "⚖️ Ajuste de Inventário"]
    )

    with tab_pos:
        _render_posicao_estoque()
    with tab_mov:
        _render_movimentacoes()
    with tab_aj:
        _render_ajuste_inventario(user)

def _render_posicao_estoque() -> None:
    tipo = st.selectbox("Tipo de item", ["TODOS", "INSUMO", "PRODUTO_ACABADO"], key="est_tipo_f")
    itens = est_svc.listar_posicao_estoque(tipo=None if tipo == "TODOS" else tipo)

    total_valor = sum(float(i["valor_estoque"]) for i in itens)
    criticos = sum(1 for i in itens if i["status_estoque"] in {"SEM_ESTOQUE", "CRITICO"})
    insumos_qtd = sum(1 for i in itens if i["tipo"] == "INSUMO")
    pa_qtd = sum(1 for i in itens if i["tipo"] == "PRODUTO_ACABADO")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Valor Total em Estoque", fmt_brl(total_valor))
    m2.metric("Itens Ativos Listados", len(itens), f"{insumos_qtd} insumos • {pa_qtd} acabados")
    m3.metric("Itens Críticos / Zerados", criticos)
    m4.metric("Custo Médio Médio", fmt_brl(total_valor / len(itens)) if itens else "R$ 0,00")

    if not itens:
        st.info("Nenhum item encontrado.")
        return

    df = pd.DataFrame(
        [
            {
                "SKU": i["sku"],
                "Produto / Insumo": i["nome"],
                "Tipo": i["tipo"],
                "Localização": f"{i['localizacao_codigo']} ({i['localizacao_nome']})",
                "Saldo Atual": fmt_qtd(i["estoque_atual"], i["unidade_medida"]),
                "Mínimo": fmt_qtd(i["estoque_minimo"], i["unidade_medida"]),
                "Custo Médio": fmt_brl(i["custo_medio"]),
                "Valor Estoque": fmt_brl(i["valor_estoque"]),
                "Situação": i["status_estoque"],
            }
            for i in itens
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

def _render_movimentacoes() -> None:
    produtos = cad_svc.listar_produtos(apenas_ativos=False)
    prod_opts = {"Todos os itens": None}
    for p in produtos:
        prod_opts[f"{p['sku']} — {p['nome']}"] = int(p["id"])

    c1, c2 = st.columns([2, 1.2])
    p_sel = c1.selectbox("Filtrar por produto", list(prod_opts.keys()), key="mov_prod_f")
    mod_sel = c2.selectbox("Módulo de origem", ["TODOS", "COMPRAS", "OPERACIONAL", "VENDAS", "ESTOQUE"], key="mov_mod_f")

    movs = est_svc.listar_movimentacoes(
        produto_id=prod_opts[p_sel],
        origem_modulo=None if mod_sel == "TODOS" else mod_sel,
        limite=200,
    )
    if not movs:
        st.info("Nenhuma movimentação encontrada para os filtros selecionados.")
        return

    df = pd.DataFrame(
        [
            {
                "ID": m["id"],
                "Data/Hora": fmt_data(m["criado_em"], com_hora=True),
                "Origem": f"{m['origem_modulo']}" + (f" #{m['origem_id']}" if m["origem_id"] else ""),
                "Tipo": m["tipo_movimentacao"],
                "SKU": m["sku"],
                "Item": m["produto_nome"],
                "Movimento": f"{'+' if m['direcao'] == 'ENTRADA' else '-'}{float(m['quantidade']):.2f} {m['unidade_medida']}",
                "Saldo Ant.": f"{float(m['saldo_anterior']):.2f}",
                "Saldo Pós": f"{float(m['saldo_posterior']):.2f}",
                "Custo Unit.": fmt_brl(m["custo_unitario"]),
                "Lote": m["lote"] or "—",
                "Observação": m["observacao"],
                "Usuário": m["criado_por"],
            }
            for m in movs
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

def _render_ajuste_inventario(user: AuthenticatedUser) -> None:
    st.info(
        "Ajustes manuais preservam integralmente o histórico imutável (`movimentacoes_estoque`), "
        "exigindo justificativa obrigatória e impedindo saldo negativo."
    )
    produtos = cad_svc.listar_produtos(apenas_ativos=True)
    if not produtos:
        st.warning("Nenhum produto ativo cadastrado.")
        return

    pmap = {
        f"{p['sku']} — {p['nome']} (Atual: {float(p['estoque_atual']):.2f} {p['unidade_medida']})": p
        for p in produtos
    }
    with st.form("form_ajuste_est", clear_on_submit=True):
        p_obj = pmap[st.selectbox("Item *", list(pmap.keys()))]
        c1, c2, c3 = st.columns(3)
        direcao = c1.selectbox("Direção *", ["ENTRADA", "SAIDA"])
        qtd = c2.number_input("Quantidade *", min_value=0.01, value=1.0, step=1.0)
        custo = c3.number_input(
            "Custo unitário (opcional, R$)",
            min_value=0.0,
            value=float(p_obj["custo_medio"]),
            step=0.5,
        )
        lote = st.text_input("Lote (opcional)")
        obs = st.text_area("Justificativa do inventário *", placeholder="Ex.: Contagem cíclica mensal — diferença de 2 pacotes.")

        if st.form_submit_button("Registrar Ajuste de Inventário", type="primary", use_container_width=True):
            try:
                res = est_svc.registrar_ajuste_inventario(
                    produto_id=int(p_obj["id"]),
                    direcao=direcao,
                    quantidade=float(qtd),
                    observacao=obs,
                    usuario_email=user.email,
                    custo_unitario=float(custo) if custo > 0 else None,
                    lote=lote,
                )
                log_audit_event(
                    user,
                    "ESTOQUE",
                    f"Ajuste {direcao} em {p_obj['sku']}: {qtd} -> Novo saldo {res['saldo_posterior']}",
                )
                st.success(
                    f"Ajuste registrado! Saldo anterior: **{res['saldo_anterior']:.2f}** ➔ "
                    f"Novo saldo: **{res['saldo_posterior']:.2f} {p_obj['unidade_medida']}**."
                )
                st.rerun()
            except RegraNegocioError as exc:
                st.error(str(exc))
