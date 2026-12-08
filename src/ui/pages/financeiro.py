from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser, log_audit_event
from src.services import cadastros_service as cad_svc
from src.services import financeiro_service as fin_svc
from src.services.exceptions import RegraNegocioError
from src.ui.components import FORMAS_PAGAMENTO, fmt_brl, fmt_data, render_module_header

def render_financeiro_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "🏦",
        "Módulo Financeiro",
        "Consolidação de Contas a Pagar, Contas a Receber, liquidações parciais ou totais e Fluxo de Caixa integrado às operações de Compras, Produção e Vendas.",
    )

    resumo = fin_svc.obter_resumo_financeiro()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Entradas Realizadas", fmt_brl(resumo["entradas_realizadas"]))
    c2.metric("Saídas Realizadas", fmt_brl(resumo["saidas_realizadas"]))
    c3.metric("Saldo em Caixa Realizado", fmt_brl(resumo["saldo_caixa"]))
    c4.metric("Saldo Projetado (Caixa + A Receber - A Pagar)", fmt_brl(resumo["saldo_projetado"]))

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("A Receber (Em Aberto)", fmt_brl(resumo["a_receber_aberto"]))
    c6.metric("A Receber (Atrasado)", fmt_brl(resumo["atrasado_receber"]))
    c7.metric("A Pagar (Em Aberto)", fmt_brl(resumo["a_pagar_aberto"]))
    c8.metric("A Pagar (Atrasado)", fmt_brl(resumo["atrasado_pagar"]))

    tab_rec, tab_pag, tab_caixa, tab_manual = st.tabs(
        ["💵 Contas a Receber", "📤 Contas a Pagar", "📈 Fluxo de Caixa Realizado", "➕ Lançamento Manual"]
    )

    with tab_rec:
        _render_carteira(user, tipo="RECEBER")
    with tab_pag:
        _render_carteira(user, tipo="PAGAR")
    with tab_caixa:
        _render_fluxo_caixa()
    with tab_manual:
        _render_lancamento_manual(user)

def _render_carteira(user: AuthenticatedUser, tipo: str) -> None:
    f_col1, f_col2 = st.columns([1.2, 1.2])
    st_f = f_col1.selectbox(
        "Status", ["TODOS", "PENDENTE", "PARCIAL", "LIQUIDADO", "CANCELADO"], key=f"fin_st_{tipo}"
    )
    orig_f = f_col2.selectbox(
        "Origem", ["TODAS", "VENDAS", "COMPRAS", "OPERACIONAL", "MANUAL"], key=f"fin_orig_{tipo}"
    )

    lancs = fin_svc.listar_lancamentos(
        tipo=tipo,
        status=None if st_f == "TODOS" else st_f,
        origem_modulo=None if orig_f == "TODAS" else orig_f,
    )

    if not lancs:
        st.info("Nenhum lançamento encontrado para os filtros aplicados.")
    else:
        df = pd.DataFrame(
            [
                {
                    "ID": l["id"],
                    "Vencimento": fmt_data(l["data_vencimento"]),
                    "Situação": l["situacao_exibicao"],
                    "Origem": f"{l['origem_modulo']}" + (f" #{l['origem_id']}" if l["origem_id"] else ""),
                    "Parceiro": l["parceiro_nome"],
                    "Categoria": l["categoria_nome"],
                    "Descrição": l["descricao"],
                    "Original": fmt_brl(l["valor_original"]),
                    "Liquidado": fmt_brl(l["valor_pago"]),
                    "Saldo Aberto": fmt_brl(l["saldo_aberto"]),
                    "Forma": l["forma_pagamento"],
                }
                for l in lancs
            ]
        )
        st.dataframe(df, use_container_width=True, hide_index=True)

    abertos = [l for l in fin_svc.listar_lancamentos(tipo=tipo) if l["status"] in {"PENDENTE", "PARCIAL"}]
    if not abertos:
        st.success(f"Não há títulos em aberto em Contas a {'Receber' if tipo == 'RECEBER' else 'Pagar'}.")
        return

    st.markdown(f"#### 💳 Registrar {'Recebimento' if tipo == 'RECEBER' else 'Pagamento'} (Liquidação)")
    amap = {
        f"#{l['id']} — {l['descricao']} | Aberto: {fmt_brl(l['saldo_aberto'])} (Venc. {fmt_data(l['data_vencimento'])})": l
        for l in abertos
    }
    sel = amap[st.selectbox("Selecione o título em aberto", list(amap.keys()), key=f"fin_sel_liq_{tipo}")]

    c_liq, c_can = st.columns([1.6, 1])
    with c_liq:
        with st.form(f"form_liq_{tipo}"):
            r1, r2, r3 = st.columns(3)
            val_liq = r1.number_input(
                "Valor a liquidar (R$) *",
                min_value=0.01,
                max_value=float(sel["saldo_aberto"]),
                value=float(sel["saldo_aberto"]),
                step=10.0,
            )
            forma_idx = FORMAS_PAGAMENTO.index(sel["forma_pagamento"]) if sel["forma_pagamento"] in FORMAS_PAGAMENTO else 0
            forma = r2.selectbox("Forma de Liquidação", FORMAS_PAGAMENTO, index=forma_idx)
            conta = r3.text_input("Conta Bancária", value="Conta Corrente Principal")
            obs = st.text_input("Observação da conciliação", placeholder="Ex.: Comprovante PIX / extrato bancário")
            if st.form_submit_button("Confirmar Liquidação", type="primary", use_container_width=True):
                try:
                    res = fin_svc.liquidar_lancamento(
                        lancamento_id=int(sel["id"]),
                        valor_liquidado=float(val_liq),
                        forma_pagamento=forma,
                        usuario_email=user.email,
                        conta_bancaria=conta,
                        observacao=obs,
                    )
                    log_audit_event(
                        user,
                        "FINANCEIRO",
                        f"Liquidação título #{sel['id']} ({tipo}): {fmt_brl(val_liq)} -> Status {res['novo_status']}",
                    )
                    st.success(
                        f"Liquidação registrada! Status atual do título #{sel['id']}: **{res['novo_status']}** "
                        f"(Saldo restante: {fmt_brl(res['saldo_restante'])})."
                    )
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

    with c_can:
        with st.container(border=True):
            st.markdown("##### Cancelar Lançamento Manual")
            st.caption("Somente títulos manuais sem liquidação podem ser cancelados diretamente no Financeiro.")
            mot = st.text_input("Motivo", key=f"fin_can_mot_{tipo}")
            if st.button("Cancelar Título Manual", use_container_width=True, key=f"fin_btn_can_{tipo}"):
                try:
                    fin_svc.cancelar_lancamento(int(sel["id"]), mot, user.email)
                    log_audit_event(user, "FINANCEIRO", f"Lançamento manual #{sel['id']} cancelado")
                    st.warning(f"Lançamento #{sel['id']} cancelado.")
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

def _render_fluxo_caixa() -> None:
    fluxo = fin_svc.listar_fluxo_caixa_realizado()
    if not fluxo:
        st.info("Ainda não há movimentações liquidadas no Fluxo de Caixa.")
        return

    df = pd.DataFrame(
        [
            {
                "ID Liq.": f["liquidacao_id"],
                "Data/Hora": fmt_data(f["data_liquidacao"], com_hora=True),
                "Direção": "🟢 ENTRADA" if f["direcao"] == "ENTRADA" else "🔴 SAÍDA",
                "Origem": f["origem_modulo"],
                "Categoria": f["categoria_financeira"],
                "Descrição": f["descricao"],
                "Forma": f["forma_pagamento"],
                "Conta": f["conta_bancaria"],
                "Valor": fmt_brl(f["impacto_caixa"]),
                "Saldo Acumulado": fmt_brl(f["saldo_acumulado"]),
                "Responsável": f["criado_por"],
            }
            for f in fluxo
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

def _render_lancamento_manual(user: AuthenticatedUser) -> None:
    st.caption("Registre despesas operacionais/administrativas (aluguel, energia, marketing, frete) ou receitas avulsas.")
    tipo = st.radio("Natureza do Lançamento", ["PAGAR", "RECEBER"], horizontal=True, key="fin_man_tipo")
    cat_tipo = "DESPESA" if tipo == "PAGAR" else "RECEITA"
    cats = cad_svc.listar_categorias_financeiras(tipo=cat_tipo, apenas_ativas=True)
    if not cats:
        st.warning("Cadastre uma categoria financeira no módulo de Cadastros.")
        return

    fornecedores = cad_svc.listar_fornecedores(apenas_ativos=True)
    clientes = cad_svc.listar_clientes(apenas_ativos=True)

    cat_map = {c["nome"]: int(c["id"]) for c in cats}
    with st.form("form_fin_manual", clear_on_submit=True):
        c1, c2 = st.columns([1.4, 2.2])
        cat_sel = c1.selectbox("Categoria Financeira *", list(cat_map.keys()))
        desc = c2.text_input("Descrição *", placeholder="Ex.: Conta de energia elétrica da torrefação")

        r1, r2, r3, r4 = st.columns(4)
        valor = r1.number_input("Valor (R$) *", min_value=0.01, value=250.0, step=10.0)
        comp = r2.date_input("Competência", value=date.today())
        venc = r3.date_input("Vencimento *", value=date.today() + timedelta(days=7))
        forma = r4.selectbox("Forma de Pagamento", FORMAS_PAGAMENTO)

        forn_id = None
        cli_id = None
        if tipo == "PAGAR" and fornecedores:
            fmap = {"— Sem fornecedor vinculado —": None}
            fmap.update({f["nome_fantasia"]: int(f["id"]) for f in fornecedores})
            forn_id = fmap[st.selectbox("Fornecedor (opcional)", list(fmap.keys()))]
        elif tipo == "RECEBER" and clientes:
            cmap = {"— Sem cliente vinculado —": None}
            cmap.update({c["nome"]: int(c["id"]) for c in clientes})
            cli_id = cmap[st.selectbox("Cliente (opcional)", list(cmap.keys()))]

        obs = st.text_input("Observações")
        liq_ja = st.checkbox("Já pago/recebido (liquidar imediatamente no Fluxo de Caixa)")

        if st.form_submit_button("Registrar Lançamento Financeiro", type="primary", use_container_width=True):
            try:
                lid = fin_svc.criar_lancamento_manual(
                    tipo=tipo,
                    categoria_financeira_id=cat_map[cat_sel],
                    descricao=desc,
                    valor_original=float(valor),
                    data_vencimento=venc,
                    data_competencia=comp,
                    fornecedor_id=forn_id,
                    cliente_id=cli_id,
                    forma_pagamento=forma,
                    observacoes=obs,
                    liquidar_agora=liq_ja,
                    usuario_email=user.email,
                )
                log_audit_event(user, "FINANCEIRO", f"Lançamento manual #{lid} ({tipo}): {desc} ({fmt_brl(valor)})")
                st.success(f"Lançamento financeiro **#{lid}** registrado com sucesso!")
                st.rerun()
            except RegraNegocioError as exc:
                st.error(str(exc))
