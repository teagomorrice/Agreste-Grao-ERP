from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser, log_audit_event
from src.services import cadastros_service as cad_svc
from src.services import vendas_service as vnd_svc
from src.services.exceptions import RegraNegocioError
from src.ui.components import (
    CANAIS_VENDA,
    FORMAS_PAGAMENTO,
    fmt_brl,
    fmt_data,
    fmt_qtd,
    render_module_header,
)

def render_vendas_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "💰",
        "Módulo de Vendas",
        "Crie orçamentos e pedidos, fature com baixa automática no Estoque e lançamento em Contas a Receber, e emita comprovantes.",
    )

    tab_nova, tab_fat, tab_hist = st.tabs(
        ["➕ Nova Venda / Orçamento", "🧾 Faturar / Cancelar Pedidos", "📋 Histórico & Comprovantes"]
    )

    with tab_nova:
        _render_nova_venda(user)
    with tab_fat:
        _render_gerenciar_vendas(user)
    with tab_hist:
        _render_historico_vendas()

def _render_nova_venda(user: AuthenticatedUser) -> None:
    clientes = cad_svc.listar_clientes(apenas_ativos=True)
    acabados = cad_svc.listar_produtos(tipo="PRODUTO_ACABADO", apenas_ativos=True)

    if not clientes or not acabados:
        st.warning("Cadastre ao menos um cliente ativo e um produto acabado ativo no módulo de Cadastros.")
        return

    if "cart_venda" not in st.session_state:
        st.session_state["cart_venda"] = []

    st.markdown("#### 1. Selecionar Produtos Acabados")
    prod_map = {
        f"{p['sku']} — {p['nome']} | {fmt_brl(p['preco_venda'])} (Disp.: {float(p['estoque_atual']):.1f} {p['unidade_medida']})": p
        for p in acabados
    }
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([2.6, 0.9, 1.1, 0.9])
        p_obj = prod_map[c1.selectbox("Produto Acabado", list(prod_map.keys()), key="vnd_sel_prod")]
        qtd = c2.number_input("Qtd", min_value=1.0, value=5.0, step=1.0, key="vnd_qtd")
        preco = c3.number_input(
            "Preço Unit. (R$)",
            min_value=0.01,
            value=float(p_obj["preco_venda"]) if float(p_obj["preco_venda"]) > 0 else 30.0,
            step=1.0,
            key="vnd_preco",
        )
        c4.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if c4.button("Adicionar", use_container_width=True, key="vnd_btn_add"):
            st.session_state["cart_venda"].append(
                {
                    "produto_id": int(p_obj["id"]),
                    "sku": p_obj["sku"],
                    "nome": p_obj["nome"],
                    "unidade": p_obj["unidade_medida"],
                    "quantidade": float(qtd),
                    "preco_unitario": float(preco),
                    "subtotal": round(float(qtd) * float(preco), 2),
                }
            )
            st.rerun()

    cart = st.session_state["cart_venda"]
    if cart:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "SKU": i["sku"],
                        "Produto": i["nome"],
                        "Qtd": fmt_qtd(i["quantidade"], i["unidade"]),
                        "Preço Unit.": fmt_brl(i["preco_unitario"]),
                        "Subtotal": fmt_brl(i["subtotal"]),
                    }
                    for i in cart
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
        sub_total = sum(i["subtotal"] for i in cart)
        ctot, cclr = st.columns([3, 1])
        ctot.info(f"Subtotal da venda ({len(cart)} itens): **{fmt_brl(sub_total)}**")
        if cclr.button("Limpar carrinho", use_container_width=True):
            st.session_state["cart_venda"] = []
            st.rerun()

    st.markdown("#### 2. Cliente, Condição Comercial e Faturamento")
    cli_map = {
        f"{c['nome']} ({c['segmento']} • Limite: {fmt_brl(c['limite_credito'])})": c for c in clientes
    }
    with st.form("form_nova_venda"):
        c_obj = cli_map[st.selectbox("Cliente *", list(cli_map.keys()))]
        r1, r2, r3, r4 = st.columns(4)
        canal = r1.selectbox("Canal de Venda *", CANAIS_VENDA)
        forma = r2.selectbox("Forma de Pagamento *", FORMAS_PAGAMENTO)
        prazo = r3.number_input("Prazo (dias)", min_value=0, value=0, step=5)
        desconto = r4.number_input("Desconto (R$)", min_value=0.0, value=0.0, step=5.0)
        obs = st.text_input("Observações comerciais", placeholder="Ex.: Entrega programada para sexta-feira")

        op1, op2 = st.columns(2)
        faturar_ja = op1.checkbox("Faturar imediatamente (baixar Estoque + gerar Contas a Receber)")
        liquidar_ja = op2.checkbox("Recebimento à vista já compensado no caixa (se faturar agora)")

        if st.form_submit_button("Registrar Venda / Orçamento", type="primary", use_container_width=True):
            if not st.session_state["cart_venda"]:
                st.error("Adicione pelo menos um produto acabado ao carrinho.")
            else:
                try:
                    res = vnd_svc.criar_venda(
                        cliente_id=int(c_obj["id"]),
                        canal_venda=canal,
                        itens=st.session_state["cart_venda"],
                        usuario_email=user.email,
                        forma_pagamento=forma,
                        prazo_pagamento_dias=int(prazo),
                        desconto_valor=float(desconto),
                        observacoes=obs,
                        status_inicial="CONFIRMADA" if faturar_ja else "ORCAMENTO",
                    )
                    log_audit_event(user, "VENDAS", f"Venda criada: {res['numero_venda']} ({fmt_brl(res['valor_total'])})")
                    msg = f"Pedido **{res['numero_venda']}** criado ({fmt_brl(res['valor_total'])})."
                    if faturar_ja:
                        fat = vnd_svc.faturar_venda(
                            venda_id=res["id"],
                            usuario_email=user.email,
                            liquidar_imediato=bool(liquidar_ja),
                        )
                        log_audit_event(
                            user,
                            "VENDAS",
                            f"Venda faturada {fat['numero_venda']}: CMV {fmt_brl(fat['custo_total_mercadoria'])}, Título #{fat['lancamento_financeiro_id']}",
                        )
                        msg += (
                            f" Faturada com sucesso! Estoque baixado, CMV **{fmt_brl(fat['custo_total_mercadoria'])}**, "
                            f"Margem Bruta **{fmt_brl(fat['margem_bruta'])}** e Título **#{fat['lancamento_financeiro_id']}** gerado."
                        )
                    st.session_state["cart_venda"] = []
                    st.success(msg)
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

def _render_gerenciar_vendas(user: AuthenticatedUser) -> None:
    vendas = [v for v in vnd_svc.listar_vendas() if v["status"] in {"ORCAMENTO", "CONFIRMADA", "FATURADA"}]
    if not vendas:
        st.info("Nenhuma venda ativa para gerenciar.")
        return

    vmap = {
        f"{v['numero_venda']} — {v['cliente_nome']} | {fmt_brl(v['valor_total'])} [{v['status']}]": v
        for v in vendas
    }
    sel = vmap[st.selectbox("Selecione o orçamento ou venda", list(vmap.keys()), key="vnd_sel_gerir")]
    itens = vnd_svc.obter_itens_venda(int(sel["id"]))

    st.markdown(
        f"**Cliente:** {sel['cliente_nome']} • **Canal:** `{sel['canal_venda']}` • "
        f"**Pagamento:** {sel['forma_pagamento']} ({sel['prazo_pagamento_dias']}d) • "
        f"**Total:** {fmt_brl(sel['valor_total'])} • **Status:** `{sel['status']}`"
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "SKU": i["sku"],
                    "Produto": i["produto_nome"],
                    "Qtd": fmt_qtd(i["quantidade"], i["unidade_medida"]),
                    "Preço Unit.": fmt_brl(i["preco_unitario"]),
                    "Subtotal": fmt_brl(i["subtotal"]),
                }
                for i in itens
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    col_a, col_b = st.columns(2)
    with col_a:
        with st.container(border=True):
            if sel["status"] in {"ORCAMENTO", "CONFIRMADA"}:
                st.markdown("##### ✅ Faturar Venda (Integração Estoque + Financeiro)")
                st.caption("Valida limite de crédito e estoque, baixa itens (`SAIDA_VENDA`) e gera Contas a Receber.")
                liq_im = st.checkbox("Liquidar recebimento à vista imediatamente no Caixa", key="vnd_fat_liq")
                if st.button("Confirmar Faturamento", type="primary", use_container_width=True):
                    try:
                        fat = vnd_svc.faturar_venda(int(sel["id"]), user.email, liquidar_imediato=liq_im)
                        log_audit_event(user, "VENDAS", f"Faturamento {fat['numero_venda']} -> Título #{fat['lancamento_financeiro_id']}")
                        st.success(
                            f"Venda **{fat['numero_venda']}** faturada! Margem bruta: **{fmt_brl(fat['margem_bruta'])}** | "
                            f"Contas a Receber **#{fat['lancamento_financeiro_id']}**."
                        )
                        st.rerun()
                    except RegraNegocioError as exc:
                        st.error(str(exc))
            else:
                st.markdown("##### 🧾 Comprovante de Venda Faturada")
                comp = vnd_svc.gerar_comprovante_texto(int(sel["id"]))
                st.code(comp, language="text")
                st.download_button(
                    "⬇️ Baixar Comprovante (.txt)",
                    data=comp.encode("utf-8"),
                    file_name=f"comprovante_{sel['numero_venda']}.txt",
                    mime="text/plain",
                    use_container_width=True,
                )

    with col_b:
        with st.container(border=True):
            st.markdown("##### ❌ Cancelar / Estornar Venda")
            st.caption(
                "Vendas faturadas sem recebimento liquidado têm estoque estornado (`ESTORNO_CANCELAMENTO`) "
                "e título financeiro cancelado automaticamente."
            )
            mot = st.text_input("Motivo do cancelamento", key="vnd_can_mot")
            if st.button("Cancelar Venda", type="secondary", use_container_width=True):
                try:
                    vnd_svc.cancelar_venda(int(sel["id"]), user.email, motivo=mot)
                    log_audit_event(user, "VENDAS", f"Venda cancelada/estornada: {sel['numero_venda']}")
                    st.warning(f"Venda {sel['numero_venda']} cancelada.")
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

def _render_historico_vendas() -> None:
    st_f = st.selectbox("Filtrar status", ["TODOS", "ORCAMENTO", "CONFIRMADA", "FATURADA", "CANCELADA"], key="vnd_hist_f")
    vendas = vnd_svc.listar_vendas(status=None if st_f == "TODOS" else st_f)
    if not vendas:
        st.info("Nenhuma venda encontrada.")
        return

    df = pd.DataFrame(
        [
            {
                "Número": v["numero_venda"],
                "Data/Hora": fmt_data(v["data_venda"], com_hora=True),
                "Cliente": v["cliente_nome"],
                "Canal": v["canal_venda"],
                "Itens": v["qtd_itens"],
                "Desconto": fmt_brl(v["desconto_valor"]),
                "Total": fmt_brl(v["valor_total"]),
                "CMV": fmt_brl(v["custo_total_mercadoria"]),
                "Margem Bruta": fmt_brl(float(v["valor_total"]) - float(v["custo_total_mercadoria"])) if v["status"] == "FATURADA" else "—",
                "Status": v["status"],
                "Responsável": v["criado_por"],
            }
            for v in vendas
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    vmap = {f"{v['numero_venda']} — {v['cliente_nome']} ({v['status']})": v["id"] for v in vendas}
    sel_id = vmap[st.selectbox("Emitir comprovante da venda", list(vmap.keys()), key="vnd_comp_sel")]
    comp_txt = vnd_svc.gerar_comprovante_texto(int(sel_id))
    with st.expander("📄 Visualizar Comprovante Completo", expanded=False):
        st.code(comp_txt, language="text")
        st.download_button(
            "⬇️ Baixar Comprovante (.txt)",
            data=comp_txt.encode("utf-8"),
            file_name=f"comprovante_venda_{sel_id}.txt",
            mime="text/plain",
        )
