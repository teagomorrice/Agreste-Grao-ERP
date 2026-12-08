from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser
from src.services.estoque_service import listar_alertas_reposicao, listar_movimentacoes
from src.services.overview_service import obter_visao_operacional
from src.ui.components import fmt_brl, fmt_data, fmt_qtd, render_module_header

def render_home_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "🏠",
        "Visão Operacional — Agreste Grão ERP",
        f"Bem-vindo(a), {user.nome}. Acompanhe o estado em tempo real dos módulos operacionais, alertas de estoque e posição financeira.",
    )

    dados = obter_visao_operacional()
    fin = dados["financeiro"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Saldo em Caixa Realizado", fmt_brl(fin["saldo_caixa"]))
    c2.metric("Contas a Receber (Aberto)", fmt_brl(fin["a_receber_aberto"]))
    c3.metric("Contas a Pagar (Aberto)", fmt_brl(fin["a_pagar_aberto"]))
    c4.metric("Saldo Projetado", fmt_brl(fin["saldo_projetado"]))

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Vendas Faturadas", fmt_brl(dados["vendas_faturadas_total"]), f"{dados['vendas_faturadas_qtd']} pedidos")
    c6.metric("Valor Imobilizado em Estoque", fmt_brl(dados["valor_estoque"]), f"{dados['produtos_ativos']} itens ativos")
    c7.metric("Compras / OPs em Aberto", f"{dados['compras_abertas']} / {dados['ops_ativas']}", "Compras / Torras")
    c8.metric("Itens em Estoque Crítico", dados["itens_criticos"], "Requer reposição" if dados["itens_criticos"] > 0 else "Normal")

    st.subheader("🔄 Fluxo Integrado entre os Módulos do ERP")
    f1, f2, f3, f4 = st.columns(4)
    with f1:
        st.markdown(
            """
            <div class="flow-card">
                <h4>1. Compras ➔ Estoque + Financeiro</h4>
                <p>Ao receber um pedido de compra, o ERP dá entrada automática dos insumos no Estoque (recalculando custo médio) e lança o título em Contas a Pagar.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f2:
        st.markdown(
            """
            <div class="flow-card">
                <h4>2. Operacional (Torra) ➔ Estoque + Financeiro</h4>
                <p>Ao iniciar a OP, consome grão verde e embalagens do Estoque. Ao concluir, calcula perda de torra, entra produto acabado e lança custo operacional.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f3:
        st.markdown(
            """
            <div class="flow-card">
                <h4>3. Vendas ➔ Estoque + Financeiro</h4>
                <p>Ao faturar uma venda, valida limite de crédito e disponibilidade, baixa o Estoque gravando o CMV e gera o título em Contas a Receber.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f4:
        st.markdown(
            """
            <div class="flow-card">
                <h4>4. Financeiro & Base Analítica (2ª VA)</h4>
                <p>As liquidações alimentam o Fluxo de Caixa imutável e preservam séries temporais completas no PostgreSQL para os dashboards de BI da 2ª VA.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()
    col_esq, col_dir = st.columns([1.05, 1.25])

    with col_esq:
        st.subheader("⚠️ Alertas de Reposição de Estoque")
        alertas = listar_alertas_reposicao()
        if not alertas:
            st.success("Todos os insumos e produtos acabados estão acima do estoque mínimo.")
        else:
            df_al = pd.DataFrame(
                [
                    {
                        "SKU": a["sku"],
                        "Item": a["nome"],
                        "Atual": fmt_qtd(a["estoque_atual"], a["unidade_medida"]),
                        "Mínimo": fmt_qtd(a["estoque_minimo"], a["unidade_medida"]),
                        "Situação": a["status_estoque"],
                    }
                    for a in alertas
                ]
            )
            st.dataframe(df_al, use_container_width=True, hide_index=True)

    with col_dir:
        st.subheader("📜 Últimas Movimentações Integradas")
        movs = listar_movimentacoes(limite=10)
        if not movs:
            st.info("Ainda não há movimentações registradas.")
        else:
            df_mov = pd.DataFrame(
                [
                    {
                        "Data/Hora": fmt_data(m["criado_em"], com_hora=True),
                        "Módulo": m["origem_modulo"],
                        "Tipo": m["tipo_movimentacao"],
                        "Item": f"{m['sku']} — {m['produto_nome'][:28]}",
                        "Qtd": f"{'+' if m['direcao'] == 'ENTRADA' else '-'}{float(m['quantidade']):.2f} {m['unidade_medida']}",
                        "Saldo Após": f"{float(m['saldo_posterior']):.2f}",
                    }
                    for m in movs
                ]
            )
            st.dataframe(df_mov, use_container_width=True, hide_index=True)
