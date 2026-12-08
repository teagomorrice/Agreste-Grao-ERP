from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser, log_audit_event
from src.services import cadastros_service as cad_svc
from src.services import compras_service as cmp_svc
from src.services.exceptions import RegraNegocioError
from src.ui.components import FORMAS_PAGAMENTO, fmt_brl, fmt_data, fmt_qtd, render_module_header

def render_compras_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "🛒",
        "Módulo de Compras",
        "Registre aquisições de grãos verdes, embalagens e insumos. Ao receber um pedido, o Estoque e o Contas a Pagar são atualizados automaticamente.",
    )

    tab_novo, tab_gerir, tab_hist = st.tabs(
        ["➕ Novo Pedido de Compra", "📥 Receber / Gerenciar Pedidos", "📋 Histórico de Compras"]
    )

    with tab_novo:
        _render_novo_pedido(user)
    with tab_gerir:
        _render_gerenciar_pedidos(user)
    with tab_hist:
        _render_historico_compras()

def _render_novo_pedido(user: AuthenticatedUser) -> None:
    fornecedores = cad_svc.listar_fornecedores(apenas_ativos=True)
    produtos = cad_svc.listar_produtos(apenas_ativos=True)

    if not fornecedores or not produtos:
        st.warning("Cadastre ao menos um fornecedor ativo e um produto ativo no módulo de Cadastros.")
        return

    if "cart_compra" not in st.session_state:
        st.session_state["cart_compra"] = []

    st.markdown("#### 1. Montar Itens do Pedido")
    prod_map = {
        f"[{p['tipo']}] {p['sku']} — {p['nome']} (Est: {float(p['estoque_atual']):.1f} {p['unidade_medida']})": p
        for p in produtos
    }
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([2.6, 1, 1.1, 0.9])
        p_label = c1.selectbox("Insumo / Produto", list(prod_map.keys()), key="cmp_add_prod")
        p_obj = prod_map[p_label]
        qtd = c2.number_input("Quantidade", min_value=0.1, value=25.0, step=5.0, key="cmp_add_qtd")
        custo_sugerido = float(p_obj["custo_medio"]) if float(p_obj["custo_medio"]) > 0 else 10.0
        custo = c3.number_input(
            "Custo Unit. (R$)", min_value=0.01, value=custo_sugerido, step=0.5, format="%.2f", key="cmp_add_custo"
        )
        c4.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if c4.button("Adicionar", use_container_width=True, key="cmp_btn_add"):
            st.session_state["cart_compra"].append(
                {
                    "produto_id": int(p_obj["id"]),
                    "sku": p_obj["sku"],
                    "nome": p_obj["nome"],
                    "unidade": p_obj["unidade_medida"],
                    "quantidade": float(qtd),
                    "custo_unitario": float(custo),
                    "subtotal": round(float(qtd) * float(custo), 2),
                }
            )
            st.rerun()

    cart = st.session_state["cart_compra"]
    if cart:
        df_cart = pd.DataFrame(
            [
                {
                    "SKU": i["sku"],
                    "Item": i["nome"],
                    "Quantidade": fmt_qtd(i["quantidade"], i["unidade"]),
                    "Custo Unit.": fmt_brl(i["custo_unitario"]),
                    "Subtotal": fmt_brl(i["subtotal"]),
                }
                for i in cart
            ]
        )
        st.dataframe(df_cart, use_container_width=True, hide_index=True)
        subtotal_itens = sum(i["subtotal"] for i in cart)
        col_tot, col_clr = st.columns([3, 1])
        col_tot.info(f"Subtotal dos itens ({len(cart)}): **{fmt_brl(subtotal_itens)}**")
        if col_clr.button("Limpar itens", use_container_width=True):
            st.session_state["cart_compra"] = []
            st.rerun()
    else:
        st.caption("Adicione um ou mais insumos acima para compor o pedido de compra.")

    st.markdown("#### 2. Dados do Fornecedor e Pagamento")
    forn_map = {f"{f['nome_fantasia']} ({f['cidade']}/{f['estado']} • {f['prazo_entrega_dias']}d)": f for f in fornecedores}
    with st.form("form_fechar_compra"):
        f_label = st.selectbox("Fornecedor *", list(forn_map.keys()))
        f_obj = forn_map[f_label]
        r1, r2, r3, r4 = st.columns(4)
        data_ped = r1.date_input("Data do Pedido", value=date.today())
        prev_ent = r2.date_input("Previsão Entrega", value=date.today() + timedelta(days=int(f_obj["prazo_entrega_dias"])))
        forma_pag = r3.selectbox("Forma de Pagamento", FORMAS_PAGAMENTO, index=1)
        prazo_pag = r4.number_input("Prazo Pagamento (dias)", min_value=0, value=30, step=5)

        r5, r6 = st.columns([1.2, 2.8])
        frete = r5.number_input("Frete (R$)", min_value=0.0, value=0.0, step=10.0)
        obs = r6.text_input("Observações", placeholder="Ex.: Safra especial peneira 16+")
        receber_ja = st.checkbox("Confirmar recebimento imediato (dar entrada no Estoque e gerar Conta a Pagar agora)")

        if st.form_submit_button("Registrar Pedido de Compra", type="primary", use_container_width=True):
            if not st.session_state["cart_compra"]:
                st.error("Adicione pelo menos um item ao pedido antes de registrar.")
            else:
                try:
                    res = cmp_svc.criar_compra(
                        fornecedor_id=int(f_obj["id"]),
                        itens=st.session_state["cart_compra"],
                        usuario_email=user.email,
                        data_pedido=data_ped,
                        data_previsao_entrega=prev_ent,
                        forma_pagamento=forma_pag,
                        prazo_pagamento_dias=int(prazo_pag),
                        valor_frete=float(frete),
                        observacoes=obs,
                    )
                    log_audit_event(user, "COMPRAS", f"Pedido criado: {res['numero_pedido']} ({fmt_brl(res['valor_total'])})")
                    msg = f"Pedido **{res['numero_pedido']}** criado no valor de {fmt_brl(res['valor_total'])}."
                    if receber_ja:
                        rec = cmp_svc.receber_compra(res["id"], usuario_email=user.email)
                        log_audit_event(
                            user,
                            "COMPRAS",
                            f"Recebimento integrado {rec['numero_pedido']}: {rec['itens_recebidos']} itens no estoque + Título #{rec['lancamento_financeiro_id']}",
                        )
                        msg += (
                            f" Recebimento confirmado: **{rec['itens_recebidos']} item(ns)** entraram no Estoque "
                            f"e Título a Pagar **#{rec['lancamento_financeiro_id']}** gerado no Financeiro!"
                        )
                    st.session_state["cart_compra"] = []
                    st.success(msg)
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

def _render_gerenciar_pedidos(user: AuthenticatedUser) -> None:
    abertas = [c for c in cmp_svc.listar_compras() if c["status"] in {"RASCUNHO", "PEDIDO_ENVIADO"}]
    if not abertas:
        st.success("Não há pedidos de compra pendentes de recebimento.")
        return

    cmap = {
        f"{c['numero_pedido']} — {c['fornecedor_nome']} | {fmt_brl(c['valor_total'])} ({c['status']})": c
        for c in abertas
    }
    sel = cmap[st.selectbox("Selecione o pedido aberto", list(cmap.keys()), key="cmp_sel_aberta")]

    itens = cmp_svc.obter_itens_compra(int(sel["id"]))
    st.markdown(f"**Fornecedor:** {sel['fornecedor_nome']} • **Pedido em:** {fmt_data(sel['data_pedido'])} • **Frete:** {fmt_brl(sel['valor_frete'])} • **Total:** {fmt_brl(sel['valor_total'])}")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "SKU": it["sku"],
                    "Item": it["produto_nome"],
                    "Quantidade": fmt_qtd(it["quantidade"], it["unidade_medida"]),
                    "Custo Unit.": fmt_brl(it["custo_unitario"]),
                    "Subtotal": fmt_brl(it["subtotal"]),
                }
                for it in itens
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    col_rec, col_can = st.columns(2)
    with col_rec:
        with st.container(border=True):
            st.markdown("##### ✅ Confirmar Recebimento (Integração Automática)")
            st.caption("Atualiza saldo e custo médio no Estoque + gera Conta a Pagar no Financeiro.")
            lote = st.text_input("Lote do fornecedor (opcional)", value=sel["numero_pedido"], key="cmp_lote_rec")
            if st.button("Confirmar Recebimento da Compra", type="primary", use_container_width=True):
                try:
                    rec = cmp_svc.receber_compra(int(sel["id"]), usuario_email=user.email, lote=lote)
                    log_audit_event(
                        user,
                        "COMPRAS",
                        f"Compra recebida: {rec['numero_pedido']} -> Estoque + Financeiro #{rec['lancamento_financeiro_id']}",
                    )
                    st.success(
                        f"Compra **{rec['numero_pedido']}** recebida! Estoque atualizado e Conta a Pagar "
                        f"**#{rec['lancamento_financeiro_id']}** (venc. {fmt_data(rec['vencimento'])}) criada."
                    )
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

    with col_can:
        with st.container(border=True):
            st.markdown("##### ❌ Cancelar Pedido")
            st.caption("Cancela o pedido sem apagar o registro histórico.")
            motivo = st.text_input("Motivo do cancelamento", placeholder="Ex.: Fornecedor sem disponibilidade")
            if st.button("Cancelar Pedido", type="secondary", use_container_width=True):
                try:
                    cmp_svc.cancelar_compra(int(sel["id"]), usuario_email=user.email, motivo=motivo)
                    log_audit_event(user, "COMPRAS", f"Compra cancelada: {sel['numero_pedido']}")
                    st.warning(f"Pedido {sel['numero_pedido']} cancelado.")
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

def _render_historico_compras() -> None:
    st_filtro = st.selectbox("Filtrar status", ["TODOS", "PEDIDO_ENVIADO", "RECEBIDA", "CANCELADA"], key="cmp_hist_st")
    compras = cmp_svc.listar_compras(status=None if st_filtro == "TODOS" else st_filtro)
    if not compras:
        st.info("Nenhuma compra encontrada para o filtro selecionado.")
        return

    df = pd.DataFrame(
        [
            {
                "Pedido": c["numero_pedido"],
                "Data": fmt_data(c["data_pedido"]),
                "Fornecedor": c["fornecedor_nome"],
                "Itens": c["qtd_itens"],
                "Frete": fmt_brl(c["valor_frete"]),
                "Total": fmt_brl(c["valor_total"]),
                "Pagamento": f"{c['forma_pagamento']} ({c['prazo_pagamento_dias']}d)",
                "Status": c["status"],
                "Recebimento": fmt_data(c["data_recebimento"], com_hora=True),
                "Responsável": c["criado_por"],
            }
            for c in compras
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    cmap = {f"{c['numero_pedido']} — {c['fornecedor_nome']}": c["id"] for c in compras}
    sel_id = cmap[st.selectbox("Ver itens detalhados do pedido", list(cmap.keys()), key="cmp_det_sel")]
    itens = cmp_svc.obter_itens_compra(int(sel_id))
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "SKU": i["sku"],
                    "Produto": i["produto_nome"],
                    "Qtd": fmt_qtd(i["quantidade"], i["unidade_medida"]),
                    "Custo Unit.": fmt_brl(i["custo_unitario"]),
                    "Subtotal": fmt_brl(i["subtotal"]),
                }
                for i in itens
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )
