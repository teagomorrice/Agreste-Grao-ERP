from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth.google_auth import AuthenticatedUser, log_audit_event
from src.services import cadastros_service as svc
from src.services.exceptions import RegraNegocioError
from src.ui.components import (
    SEGMENTOS_CLIENTE,
    UNIDADES_MEDIDA,
    fmt_brl,
    fmt_qtd,
    render_module_header,
)

def render_cadastros_page(user: AuthenticatedUser) -> None:
    render_module_header(
        "🗂️",
        "Módulo de Cadastros",
        "Gerencie as entidades mestras que alimentam todos os demais módulos do ERP (Insumos, Produtos Acabados, Fornecedores, Clientes e Classificações).",
    )

    tab_prod, tab_forn, tab_cli, tab_aux = st.tabs(
        ["☕ Produtos & Insumos", "🚚 Fornecedores", "🤝 Clientes", "⚙️ Categorias & Localizações"]
    )

    with tab_prod:
        _render_tab_produtos(user)
    with tab_forn:
        _render_tab_fornecedores(user)
    with tab_cli:
        _render_tab_clientes(user)
    with tab_aux:
        _render_tab_auxiliares(user)

def _render_tab_produtos(user: AuthenticatedUser) -> None:
    categorias = svc.listar_categorias_produto(apenas_ativas=True)
    localizacoes = svc.listar_localizacoes(apenas_ativas=True)

    col_filtro, _ = st.columns([1.2, 2.8])
    tipo_filtro = col_filtro.selectbox(
        "Filtrar por tipo", ["TODOS", "INSUMO", "PRODUTO_ACABADO"], key="cad_prod_filtro"
    )
    produtos = svc.listar_produtos(
        tipo=None if tipo_filtro == "TODOS" else tipo_filtro, apenas_ativos=False
    )

    if produtos:
        df = pd.DataFrame(
            [
                {
                    "ID": p["id"],
                    "SKU": p["sku"],
                    "Nome": p["nome"],
                    "Tipo": p["tipo"],
                    "Categoria": p["categoria_nome"],
                    "Localização": p["localizacao_codigo"],
                    "Estoque": fmt_qtd(p["estoque_atual"], p["unidade_medida"]),
                    "Mínimo": fmt_qtd(p["estoque_minimo"], p["unidade_medida"]),
                    "Custo Médio": fmt_brl(p["custo_medio"]),
                    "Preço Venda": fmt_brl(p["preco_venda"]) if p["tipo"] == "PRODUTO_ACABADO" else "—",
                    "Status": "Ativo" if p["ativo"] else "Inativo",
                }
                for p in produtos
            ]
        )
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum produto cadastrado ainda.")

    col_novo, col_edit = st.columns(2)

    with col_novo:
        with st.expander("➕ Cadastrar Novo Produto / Insumo", expanded=False):
            if not categorias or not localizacoes:
                st.warning("Cadastre ao menos uma categoria e uma localização na aba auxiliar primeiro.")
            else:
                with st.form("form_novo_produto", clear_on_submit=True):
                    sku = st.text_input("SKU *", placeholder="Ex.: PA-BOURB-500G ou INS-EMB-500")
                    nome = st.text_input("Nome do item *", placeholder="Ex.: Café Bourbon Amarelo 500g")
                    tipo = st.selectbox("Tipo *", ["INSUMO", "PRODUTO_ACABADO"])
                    cat_opt = {f"{c['nome']} ({c['tipo_padrao']})": c["id"] for c in categorias}
                    cat_sel = st.selectbox("Categoria *", list(cat_opt.keys()))
                    loc_opt = {f"{l['codigo']} — {l['nome']}": l["id"] for l in localizacoes}
                    loc_sel = st.selectbox("Localização Padrão *", list(loc_opt.keys()))
                    c1, c2 = st.columns(2)
                    un = c1.selectbox("Unidade *", UNIDADES_MEDIDA)
                    peso = c2.number_input("Peso unitário (kg) *", min_value=0.001, value=0.25, step=0.05, format="%.3f")
                    c3, c4, c5 = st.columns(3)
                    custo_ini = c3.number_input("Custo base (R$)", min_value=0.0, value=0.0, step=0.5)
                    preco_venda = c4.number_input("Preço venda (R$)", min_value=0.0, value=35.0 if tipo == "PRODUTO_ACABADO" else 0.0, step=1.0)
                    est_min = c5.number_input("Estoque mínimo", min_value=0.0, value=20.0, step=5.0)
                    submitted = st.form_submit_button("Salvar Produto", type="primary", use_container_width=True)
                    if submitted:
                        try:
                            pid = svc.criar_produto(
                                sku=sku,
                                nome=nome,
                                tipo=tipo,
                                categoria_id=cat_opt[cat_sel],
                                localizacao_id=loc_opt[loc_sel],
                                unidade_medida=un,
                                peso_unitario_kg=peso,
                                custo_medio=custo_ini,
                                preco_venda=preco_venda,
                                estoque_minimo=est_min,
                                usuario_email=user.email,
                            )
                            log_audit_event(user, "CADASTROS", f"Produto criado: {sku.upper()} (ID {pid})")
                            st.success(f"Produto '{sku.upper()}' cadastrado com sucesso!")
                            st.rerun()
                        except RegraNegocioError as exc:
                            st.error(str(exc))

    with col_edit:
        with st.expander("✏️ Editar ou Inativar Produto Existente", expanded=False):
            if not produtos:
                st.caption("Nenhum produto disponível para edição.")
            else:
                prod_map = {f"{p['sku']} — {p['nome']}": p for p in produtos}
                prod_label = st.selectbox("Selecione o produto", list(prod_map.keys()), key="sel_edit_prod")
                p_sel = prod_map[prod_label]

                cat_opt = {c["nome"]: c["id"] for c in categorias}
                loc_opt = {f"{l['codigo']} — {l['nome']}": l["id"] for l in localizacoes}
                cat_names = list(cat_opt.keys())
                loc_names = list(loc_opt.keys())
                cat_idx = cat_names.index(p_sel["categoria_nome"]) if p_sel["categoria_nome"] in cat_names else 0
                loc_match = f"{p_sel['localizacao_codigo']} — {p_sel['localizacao_nome']}"
                loc_idx = loc_names.index(loc_match) if loc_match in loc_names else 0

                with st.form("form_edit_produto"):
                    e_nome = st.text_input("Nome", value=p_sel["nome"])
                    e_cat = st.selectbox("Categoria", cat_names, index=cat_idx)
                    e_loc = st.selectbox("Localização", loc_names, index=loc_idx)
                    ec1, ec2, ec3 = st.columns(3)
                    e_peso = ec1.number_input("Peso (kg)", min_value=0.001, value=float(p_sel["peso_unitario_kg"]), format="%.3f")
                    e_preco = ec2.number_input("Preço venda (R$)", min_value=0.0, value=float(p_sel["preco_venda"]))
                    e_min = ec3.number_input("Estoque mínimo", min_value=0.0, value=float(p_sel["estoque_minimo"]))
                    e_ativo = st.checkbox("Produto ativo", value=bool(p_sel["ativo"]))
                    b1, b2 = st.columns(2)
                    salvar = b1.form_submit_button("Atualizar", type="primary", use_container_width=True)
                    remover = b2.form_submit_button("Remover / Inativar", use_container_width=True)

                    if salvar:
                        try:
                            svc.atualizar_produto(
                                produto_id=int(p_sel["id"]),
                                nome=e_nome,
                                categoria_id=cat_opt[e_cat],
                                localizacao_id=loc_opt[e_loc],
                                peso_unitario_kg=e_peso,
                                preco_venda=e_preco,
                                estoque_minimo=e_min,
                                ativo=e_ativo,
                            )
                            log_audit_event(user, "CADASTROS", f"Produto atualizado: {p_sel['sku']}")
                            st.success("Produto atualizado!")
                            st.rerun()
                        except RegraNegocioError as exc:
                            st.error(str(exc))

                    if remover:
                        try:
                            res = svc.remover_ou_inativar_produto(int(p_sel["id"]))
                            log_audit_event(user, "CADASTROS", f"Produto {p_sel['sku']}: {res}")
                            st.success(f"Operação concluída: produto {res.lower()} (histórico preservado quando aplicável).")
                            st.rerun()
                        except RegraNegocioError as exc:
                            st.error(str(exc))

def _render_tab_fornecedores(user: AuthenticatedUser) -> None:
    fornecedores = svc.listar_fornecedores(apenas_ativos=False)
    if fornecedores:
        df = pd.DataFrame(
            [
                {
                    "ID": f["id"],
                    "Nome Fantasia": f["nome_fantasia"],
                    "Razão Social": f["razao_social"],
                    "CNPJ/CPF": f["documento"],
                    "Cidade/UF": f"{f['cidade']}/{f['estado']}",
                    "Prazo Entrega": f"{f['prazo_entrega_dias']} dias",
                    "Telefone": f["telefone"],
                    "Status": "Ativo" if f["ativo"] else "Inativo",
                }
                for f in fornecedores
            ]
        )
        st.dataframe(df, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        with st.expander("➕ Novo Fornecedor", expanded=False):
            with st.form("form_novo_forn", clear_on_submit=True):
                rs = st.text_input("Razão Social *")
                nf = st.text_input("Nome Fantasia *")
                doc = st.text_input("CNPJ ou CPF *", placeholder="00.000.000/0001-00")
                a1, a2 = st.columns(2)
                em = a1.text_input("E-mail")
                tel = a2.text_input("Telefone")
                b1, b2, b3 = st.columns([2, 1, 1.3])
                cid = b1.text_input("Cidade *", value="Garanhuns")
                uf = b2.text_input("UF *", value="PE", max_chars=2)
                prazo = b3.number_input("Entrega (dias)", min_value=0, value=5, step=1)
                if st.form_submit_button("Cadastrar Fornecedor", type="primary", use_container_width=True):
                    try:
                        fid = svc.criar_fornecedor(rs, nf, doc, em, tel, cid, uf, int(prazo), user.email)
                        log_audit_event(user, "CADASTROS", f"Fornecedor criado: {nf} (ID {fid})")
                        st.success("Fornecedor cadastrado!")
                        st.rerun()
                    except RegraNegocioError as exc:
                        st.error(str(exc))

    with c2:
        with st.expander("✏️ Editar Fornecedor", expanded=False):
            if not fornecedores:
                st.caption("Nenhum fornecedor cadastrado.")
            else:
                fmap = {f"{f['nome_fantasia']} ({f['documento']})": f for f in fornecedores}
                fsel = fmap[st.selectbox("Selecione o fornecedor", list(fmap.keys()), key="sel_edit_forn")]
                with st.form("form_edit_forn"):
                    e_rs = st.text_input("Razão Social", value=fsel["razao_social"])
                    e_nf = st.text_input("Nome Fantasia", value=fsel["nome_fantasia"])
                    ea1, ea2 = st.columns(2)
                    e_em = ea1.text_input("E-mail", value=fsel["email"] or "")
                    e_tel = ea2.text_input("Telefone", value=fsel["telefone"] or "")
                    eb1, eb2, eb3 = st.columns([2, 1, 1.3])
                    e_cid = eb1.text_input("Cidade", value=fsel["cidade"])
                    e_uf = eb2.text_input("UF", value=fsel["estado"], max_chars=2)
                    e_prazo = eb3.number_input("Entrega (dias)", min_value=0, value=int(fsel["prazo_entrega_dias"]))
                    e_ativo = st.checkbox("Fornecedor ativo", value=bool(fsel["ativo"]))
                    if st.form_submit_button("Atualizar Fornecedor", type="primary", use_container_width=True):
                        try:
                            svc.atualizar_fornecedor(
                                int(fsel["id"]), e_rs, e_nf, e_em, e_tel, e_cid, e_uf, int(e_prazo), e_ativo
                            )
                            log_audit_event(user, "CADASTROS", f"Fornecedor atualizado: {e_nf}")
                            st.success("Fornecedor atualizado!")
                            st.rerun()
                        except RegraNegocioError as exc:
                            st.error(str(exc))

def _render_tab_clientes(user: AuthenticatedUser) -> None:
    clientes = svc.listar_clientes(apenas_ativos=False)
    if clientes:
        df = pd.DataFrame(
            [
                {
                    "ID": c["id"],
                    "Nome": c["nome"],
                    "Segmento": c["segmento"],
                    "CNPJ/CPF": c["documento"],
                    "Cidade/UF": f"{c['cidade']}/{c['estado']}",
                    "Limite Crédito": fmt_brl(c["limite_credito"]),
                    "Telefone": c["telefone"],
                    "Status": "Ativo" if c["ativo"] else "Inativo",
                }
                for c in clientes
            ]
        )
        st.dataframe(df, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        with st.expander("➕ Novo Cliente", expanded=False):
            with st.form("form_novo_cli", clear_on_submit=True):
                nm = st.text_input("Nome / Razão Social *")
                seg = st.selectbox("Segmento *", SEGMENTOS_CLIENTE)
                doc = st.text_input("CNPJ ou CPF *")
                a1, a2 = st.columns(2)
                em = a1.text_input("E-mail")
                tel = a2.text_input("Telefone")
                b1, b2, b3 = st.columns([2, 1, 1.5])
                cid = b1.text_input("Cidade *", value="Garanhuns")
                uf = b2.text_input("UF *", value="PE", max_chars=2)
                lim = b3.number_input("Limite Crédito (R$)", min_value=0.0, value=3000.0, step=500.0)
                if st.form_submit_button("Cadastrar Cliente", type="primary", use_container_width=True):
                    try:
                        cid_new = svc.criar_cliente(nm, seg, doc, em, tel, cid, uf, lim, user.email)
                        log_audit_event(user, "CADASTROS", f"Cliente criado: {nm} (ID {cid_new})")
                        st.success("Cliente cadastrado!")
                        st.rerun()
                    except RegraNegocioError as exc:
                        st.error(str(exc))

    with c2:
        with st.expander("✏️ Editar Cliente", expanded=False):
            if not clientes:
                st.caption("Nenhum cliente cadastrado.")
            else:
                cmap = {f"{c['nome']} ({c['documento']})": c for c in clientes}
                csel = cmap[st.selectbox("Selecione o cliente", list(cmap.keys()), key="sel_edit_cli")]
                with st.form("form_edit_cli"):
                    e_nm = st.text_input("Nome", value=csel["nome"])
                    seg_idx = SEGMENTOS_CLIENTE.index(csel["segmento"]) if csel["segmento"] in SEGMENTOS_CLIENTE else 0
                    e_seg = st.selectbox("Segmento", SEGMENTOS_CLIENTE, index=seg_idx)
                    ea1, ea2 = st.columns(2)
                    e_em = ea1.text_input("E-mail", value=csel["email"] or "")
                    e_tel = ea2.text_input("Telefone", value=csel["telefone"] or "")
                    eb1, eb2, eb3 = st.columns([2, 1, 1.5])
                    e_cid = eb1.text_input("Cidade", value=csel["cidade"])
                    e_uf = eb2.text_input("UF", value=csel["estado"], max_chars=2)
                    e_lim = eb3.number_input("Limite Crédito (R$)", min_value=0.0, value=float(csel["limite_credito"]), step=500.0)
                    e_ativo = st.checkbox("Cliente ativo", value=bool(csel["ativo"]))
                    if st.form_submit_button("Atualizar Cliente", type="primary", use_container_width=True):
                        try:
                            svc.atualizar_cliente(
                                int(csel["id"]), e_nm, e_seg, e_em, e_tel, e_cid, e_uf, e_lim, e_ativo
                            )
                            log_audit_event(user, "CADASTROS", f"Cliente atualizado: {e_nm}")
                            st.success("Cliente atualizado!")
                            st.rerun()
                        except RegraNegocioError as exc:
                            st.error(str(exc))

def _render_tab_auxiliares(user: AuthenticatedUser) -> None:
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("#### Categorias de Produto")
        cats = svc.listar_categorias_produto()
        if cats:
            st.dataframe(
                pd.DataFrame([{"Nome": c["nome"], "Tipo": c["tipo_padrao"]} for c in cats]),
                use_container_width=True,
                hide_index=True,
            )
        with st.form("form_cat_prod", clear_on_submit=True):
            cn = st.text_input("Nova categoria *")
            ct = st.selectbox("Tipo padrão", ["INSUMO", "PRODUTO_ACABADO"])
            cd = st.text_input("Descrição")
            if st.form_submit_button("Adicionar Categoria", use_container_width=True):
                try:
                    svc.criar_categoria_produto(cn, ct, cd)
                    log_audit_event(user, "CADASTROS", f"Categoria produto criada: {cn}")
                    st.success("Categoria adicionada!")
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

    with col2:
        st.markdown("#### Localizações de Estoque")
        locs = svc.listar_localizacoes()
        if locs:
            st.dataframe(
                pd.DataFrame([{"Código": l["codigo"], "Localização": l["nome"]} for l in locs]),
                use_container_width=True,
                hide_index=True,
            )
        with st.form("form_loc_est", clear_on_submit=True):
            lc = st.text_input("Código *", placeholder="Ex.: DEP-02")
            ln = st.text_input("Nome *", placeholder="Ex.: Câmara Fria")
            ld = st.text_input("Descrição")
            if st.form_submit_button("Adicionar Localização", use_container_width=True):
                try:
                    svc.criar_localizacao(lc, ln, ld)
                    log_audit_event(user, "CADASTROS", f"Localização criada: {lc.upper()}")
                    st.success("Localização adicionada!")
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))

    with col3:
        st.markdown("#### Plano de Contas (Financeiro)")
        cfins = svc.listar_categorias_financeiras(apenas_ativas=False)
        if cfins:
            st.dataframe(
                pd.DataFrame([{"Categoria": c["nome"], "Tipo": c["tipo"]} for c in cfins]),
                use_container_width=True,
                hide_index=True,
            )
        with st.form("form_cat_fin", clear_on_submit=True):
            fn = st.text_input("Nova conta *")
            ft = st.selectbox("Natureza", ["DESPESA", "RECEITA"])
            fd = st.text_input("Descrição")
            if st.form_submit_button("Adicionar Conta", use_container_width=True):
                try:
                    svc.criar_categoria_financeira(fn, ft, fd)
                    log_audit_event(user, "CADASTROS", f"Categoria financeira criada: {fn}")
                    st.success("Conta adicionada!")
                    st.rerun()
                except RegraNegocioError as exc:
                    st.error(str(exc))
