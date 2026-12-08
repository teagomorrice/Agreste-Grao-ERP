from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser, log_audit_event
from src.services import cadastros_service as cad_svc
from src.services import operacional_service as op_svc
from src.services.exceptions import RegraNegocioError
from src.ui.components import (
    PERFIS_TORRA,
    TIPOS_MOAGEM,
    fmt_brl,
    fmt_data,
    fmt_qtd,
    render_module_header,
)

def render_operacional_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "🔥",
        "Módulo Operacional — Ordens de Produção e Torra",
        "Transforme insumos (grão verde, embalagens e rótulos) em lotes de café torrado. Controla consumo de estoque, perda de torra (%) e custo real de produção.",
    )

    tab_nova, tab_exec, tab_hist = st.tabs(
        ["➕ Planejar Ordem de Torra", "⚙️ Executar / Concluir Lotes", "📋 Histórico de Produção"]
    )

    with tab_nova:
        _render_nova_op(user)
    with tab_exec:
        _render_executar_op(user)
    with tab_hist:
        _render_historico_op()

def _render_nova_op(user: AuthenticatedUser) -> None:
    acabados = cad_svc.listar_produtos(tipo="PRODUTO_ACABADO", apenas_ativos=True)
    insumos = cad_svc.listar_produtos(tipo="INSUMO", apenas_ativos=True)

    if not acabados or not insumos:
        st.warning("Cadastre produtos acabados e insumos ativos no módulo de Cadastros.")
        return

    if "cart_op_insumos" not in st.session_state:
        st.session_state["cart_op_insumos"] = []

    st.markdown("#### 1. Composição de Insumos do Lote (Receita / BOM)")
    ins_map = {
        f"{i['sku']} — {i['nome']} (Disp.: {float(i['estoque_atual']):.2f} {i['unidade_medida']})": i
        for i in insumos
    }
    with st.container(border=True):
        c1, c2, c3 = st.columns([2.8, 1.1, 1])
        i_obj = ins_map[c1.selectbox("Insumo a consumir", list(ins_map.keys()), key="op_sel_ins")]
        qtd_ins = c2.number_input("Quantidade", min_value=0.1, value=15.0, step=1.0, key="op_qtd_ins")
        c3.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if c3.button("Adicionar Insumo", use_container_width=True, key="op_btn_add_ins"):
            st.session_state["cart_op_insumos"].append(
                {
                    "insumo_id": int(i_obj["id"]),
                    "sku": i_obj["sku"],
                    "nome": i_obj["nome"],
                    "unidade": i_obj["unidade_medida"],
                    "quantidade_planejada": float(qtd_ins),
                    "custo_est": round(float(qtd_ins) * float(i_obj["custo_medio"]), 2),
                }
            )
            st.rerun()

    cart = st.session_state["cart_op_insumos"]
    if cart:
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "SKU": it["sku"],
                        "Insumo": it["nome"],
                        "Qtd Planejada": fmt_qtd(it["quantidade_planejada"], it["unidade"]),
                        "Custo Estimado": fmt_brl(it["custo_est"]),
                    }
                    for it in cart
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
        c_info, c_limp = st.columns([3, 1])
        c_info.info(f"Custo estimado de insumos: **{fmt_brl(sum(i['custo_est'] for i in cart))}**")
        if c_limp.button("Limpar insumos", use_container_width=True):
            st.session_state["cart_op_insumos"] = []
            st.rerun()

    st.markdown("#### 2. Especificação do Produto Acabado e Perfil de Torra")
    pa_map = {f"{p['sku']} — {p['nome']}": p for p in acabados}
    with st.form("form_criar_op"):
        pa_obj = pa_map[st.selectbox("Produto Acabado a Produzir *", list(pa_map.keys()))]
        r1, r2, r3 = st.columns(3)
        perfil = r1.selectbox("Perfil de Torra *", PERFIS_TORRA, index=1)
        moagem = r2.selectbox("Moagem *", TIPOS_MOAGEM)
        qtd_plan = r3.number_input("Qtd Planejada (unidades/pacotes) *", min_value=1.0, value=48.0, step=4.0)
        obs = st.text_input("Notas técnicas da torra", placeholder="Ex.: Curva de torra 11min, primeiro crack 8m40s")
        iniciar_ja = st.checkbox("Iniciar produção imediatamente (consumir insumos do Estoque agora)")

        if st.form_submit_button("Criar Ordem de Produção", type="primary", use_container_width=True):
            if not st.session_state["cart_op_insumos"]:
                st.error("Adicione pelo menos um insumo à composição do lote.")
            else:
                try:
                    res = op_svc.criar_ordem_producao(
                        produto_acabado_id=int(pa_obj["id"]),
                        perfil_torra=perfil,
                        moagem=moagem,
                        quantidade_planejada=float(qtd_plan),
                        insumos=st.session_state["cart_op_insumos"],
                        usuario_email=user.email,
                        observacoes=obs,
                    )
                    log_audit_event(user, "OPERACIONAL", f"Ordem de Produção criada: {res['codigo_lote']}")
                    msg = f"Ordem **{res['codigo_lote']}** planejada com sucesso!"
                    if iniciar_ja:
                        ini = op_svc.iniciar_ordem_producao(res["id"], usuario_email=user.email)
                        log_audit_event(user, "OPERACIONAL", f"OP iniciada: {ini['codigo_lote']} (Insumos consumidos)")
                        msg += f" Produção iniciada e insumos baixados do Estoque (custo insumos: {fmt_brl(ini['custo_insumos'])})."
                    st.session_state["cart_op_insumos"] = []
                    st.success(msg)
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

def _render_executar_op(user: AuthenticatedUser) -> None:
    ativas = [o for o in op_svc.listar_ordens_producao() if o["status"] in {"PLANEJADA", "EM_PRODUCAO"}]
    if not ativas:
        st.success("Não há ordens de produção pendentes ou em execução no momento.")
        return

    omap = {
        f"{o['codigo_lote']} — {o['produto_nome']} | {o['perfil_torra']} [{o['status']}]": o
        for o in ativas
    }
    sel = omap[st.selectbox("Selecione a Ordem de Produção", list(omap.keys()), key="op_sel_exec")]
    insumos = op_svc.obter_insumos_ordem(int(sel["id"]))

    st.markdown(
        f"**Lote:** `{sel['codigo_lote']}` • **Produto:** {sel['produto_nome']} • "
        f"**Torra/Moagem:** {sel['perfil_torra']} / {sel['moagem']} • **Status:** `{sel['status']}`"
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "SKU": i["sku"],
                    "Insumo": i["insumo_nome"],
                    "Planejado": fmt_qtd(i["quantidade_planejada"], i["unidade_medida"]),
                    "Consumido": fmt_qtd(i["quantidade_consumida"], i["unidade_medida"]),
                    "Estoque Atual": fmt_qtd(i["estoque_atual"], i["unidade_medida"]),
                    "Custo": fmt_brl(i["subtotal_custo"]),
                }
                for i in insumos
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    col_acao, col_can = st.columns([1.4, 1])

    with col_acao:
        with st.container(border=True):
            if sel["status"] == "PLANEJADA":
                st.markdown("##### ▶️ Iniciar Produção / Torra")
                st.caption("Valida disponibilidade e realiza baixa automática dos insumos no Estoque (`SAIDA_PRODUCAO`).")
                if st.button("Iniciar Torra e Consumir Insumos", type="primary", use_container_width=True):
                    try:
                        res = op_svc.iniciar_ordem_producao(int(sel["id"]), usuario_email=user.email)
                        log_audit_event(user, "OPERACIONAL", f"OP iniciada: {res['codigo_lote']}")
                        st.success(
                            f"Lote **{res['codigo_lote']}** iniciado! Custo total de insumos consumidos: "
                            f"**{fmt_brl(res['custo_insumos'])}**."
                        )
                        st.rerun()
                    except RegraNegocioError as exc:
                        st.error(str(exc))
            else:
                st.markdown("##### ✅ Concluir Lote (Integrar Estoque + Financeiro)")
                st.caption("Calcula perda de torra, atualiza estoque/custo médio do produto acabado e lança custo operacional.")
                with st.form("form_concluir_op"):
                    c1, c2, c3 = st.columns(3)
                    qtd_prod = c1.number_input(
                        "Qtd Real Produzida *", min_value=0.1, value=float(sel["quantidade_planejada"]), step=1.0
                    )
                    peso_verde = float(sel["peso_grao_verde_kg"])
                    peso_torr_sug = round(peso_verde * 0.80, 2) if peso_verde > 0 else 0.0
                    peso_torr = c2.number_input(
                        "Peso Torrado (kg)", min_value=0.0, value=peso_torr_sug, step=0.5
                    )
                    custo_op = c3.number_input(
                        "Custo Operacional (R$)", min_value=0.0, value=85.0, step=10.0,
                        help="Gás, energia elétrica do torrador e mão de obra direta. Se > 0, gera Conta a Pagar."
                    )
                    obs_conc = st.text_input("Observações de qualidade / cupping")
                    if st.form_submit_button("Concluir Ordem e Dar Entrada no Estoque", type="primary", use_container_width=True):
                        try:
                            res = op_svc.concluir_ordem_producao(
                                ordem_id=int(sel["id"]),
                                quantidade_produzida=float(qtd_prod),
                                peso_torrado_kg=float(peso_torr),
                                custo_operacional=float(custo_op),
                                usuario_email=user.email,
                                observacoes=obs_conc,
                            )
                            log_audit_event(
                                user,
                                "OPERACIONAL",
                                f"OP concluída {res['codigo_lote']}: +{res['quantidade_produzida']} un, perda {res['perda_torra_percentual']}%",
                            )
                            extra = (
                                f" Conta a Pagar **#{res['lancamento_financeiro_id']}** lançada no Financeiro."
                                if res["lancamento_financeiro_id"]
                                else ""
                            )
                            st.success(
                                f"Lote **{res['codigo_lote']}** concluído! Perda de torra: **{res['perda_torra_percentual']:.1f}%** | "
                                f"Custo unitário real: **{fmt_brl(res['custo_unitario_final'])}**.{extra}"
                            )
                            st.rerun()
                        except RegraNegocioError as exc:
                            st.error(str(exc))

    with col_can:
        with st.container(border=True):
            st.markdown("##### ❌ Cancelar Ordem")
            st.caption(
                "Se a ordem já estiver `EM_PRODUCAO`, os insumos consumidos serão automaticamente estornados ao Estoque."
            )
            motivo = st.text_input("Motivo do cancelamento", key="op_can_mot")
            if st.button("Cancelar Ordem de Produção", use_container_width=True):
                try:
                    op_svc.cancelar_ordem_producao(int(sel["id"]), usuario_email=user.email, motivo=motivo)
                    log_audit_event(user, "OPERACIONAL", f"OP cancelada: {sel['codigo_lote']}")
                    st.warning(f"Ordem {sel['codigo_lote']} cancelada com integridade de estoque preservada.")
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

def _render_historico_op() -> None:
    st_f = st.selectbox("Filtrar status", ["TODOS", "PLANEJADA", "EM_PRODUCAO", "CONCLUIDA", "CANCELADA"], key="op_hist_f")
    ops = op_svc.listar_ordens_producao(status=None if st_f == "TODOS" else st_f)
    if not ops:
        st.info("Nenhuma ordem de produção encontrada.")
        return

    df = pd.DataFrame(
        [
            {
                "Lote": o["codigo_lote"],
                "Produto Acabado": o["produto_nome"],
                "Torra": o["perfil_torra"],
                "Moagem": o["moagem"],
                "Planejado": fmt_qtd(o["quantidade_planejada"], o["unidade_medida"]),
                "Produzido": fmt_qtd(o["quantidade_produzida"], o["unidade_medida"]),
                "Perda Torra": f"{float(o['perda_torra_percentual']):.1f}%",
                "Custo Insumos": fmt_brl(o["custo_insumos"]),
                "Custo Operac.": fmt_brl(o["custo_operacional"]),
                "Custo Unit.": fmt_brl(o["custo_unitario_final"]),
                "Status": o["status"],
                "Conclusão": fmt_data(o["data_conclusao"], com_hora=True),
            }
            for o in ops
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)
