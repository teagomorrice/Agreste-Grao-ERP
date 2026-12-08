from __future__ import annotations

from datetime import date, timedelta

import pytest

from src.services import cadastros_service as cad_svc
from src.services import compras_service as cmp_svc
from src.services import estoque_service as est_svc
from src.services import financeiro_service as fin_svc
from src.services import operacional_service as op_svc
from src.services import overview_service as ov_svc
from src.services import vendas_service as vnd_svc
from src.services.exceptions import RegraNegocioError

TEST_USER = "avaliador@ufape.edu.br"

def test_cadastros_crud_e_validacoes(erp_db):
    cats = cad_svc.listar_categorias_produto(apenas_ativas=True)
    locs = cad_svc.listar_localizacoes(apenas_ativas=True)
    assert len(cats) >= 5
    assert len(locs) >= 4

    cat_pa = next(c["id"] for c in cats if c["tipo_padrao"] == "PRODUTO_ACABADO")
    loc_pa = next(l["id"] for l in locs if l["codigo"] == "DEP-PA")

    pid = cad_svc.criar_produto(
        sku="PA-TEST-500G",
        nome="Café Teste Especial 500g",
        tipo="PRODUTO_ACABADO",
        categoria_id=cat_pa,
        localizacao_id=loc_pa,
        unidade_medida="pct",
        peso_unitario_kg=0.5,
        custo_medio=20.0,
        preco_venda=55.0,
        estoque_minimo=10.0,
        usuario_email=TEST_USER,
    )
    assert pid > 0

    with pytest.raises(RegraNegocioError, match="Já existe um produto"):
        cad_svc.criar_produto(
            sku="PA-TEST-500G",
            nome="Duplicado",
            tipo="PRODUTO_ACABADO",
            categoria_id=cat_pa,
            localizacao_id=loc_pa,
            unidade_medida="pct",
            peso_unitario_kg=0.5,
            custo_medio=20.0,
            preco_venda=55.0,
            estoque_minimo=10.0,
            usuario_email=TEST_USER,
        )

    with pytest.raises(RegraNegocioError, match="preço de venda maior que zero"):
        cad_svc.criar_produto(
            sku="PA-ZERO-250",
            nome="Sem Preço",
            tipo="PRODUTO_ACABADO",
            categoria_id=cat_pa,
            localizacao_id=loc_pa,
            unidade_medida="pct",
            peso_unitario_kg=0.25,
            custo_medio=10.0,
            preco_venda=0.0,
            estoque_minimo=5.0,
            usuario_email=TEST_USER,
        )

    cad_svc.atualizar_produto(pid, "Café Teste Editado 500g", cat_pa, loc_pa, 0.5, 59.9, 12.0, True)
    res_rem = cad_svc.remover_ou_inativar_produto(pid)
    assert res_rem == "REMOVIDO"

def test_fluxo_completo_compras_estoque_financeiro(erp_db):
    forn = cad_svc.listar_fornecedores(apenas_ativos=True)[0]
    insumo = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["sku"] == "INS-GV-BOURBON")
    saldo_antes = float(insumo["estoque_atual"])
    custo_antes = float(insumo["custo_medio"])

    compra = cmp_svc.criar_compra(
        fornecedor_id=int(forn["id"]),
        itens=[{"produto_id": int(insumo["id"]), "quantidade": 50.0, "custo_unitario": 40.0}],
        usuario_email=TEST_USER,
        forma_pagamento="BOLETO",
        prazo_pagamento_dias=30,
        valor_frete=100.0,
        observacoes="Teste integração compra",
    )
    assert compra["valor_total"] == pytest.approx(2100.0, abs=0.01)

    rec = cmp_svc.receber_compra(compra["id"], usuario_email=TEST_USER, lote="LOTE-CMP-TEST")
    assert rec["itens_recebidos"] == 1
    assert rec["lancamento_financeiro_id"] > 0

    insumo_pos = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["id"] == insumo["id"])
    assert float(insumo_pos["estoque_atual"]) == pytest.approx(saldo_antes + 50.0, abs=0.001)
    esperado_cm = ((saldo_antes * custo_antes) + (50.0 * 42.0)) / (saldo_antes + 50.0)
    assert float(insumo_pos["custo_medio"]) == pytest.approx(esperado_cm, abs=0.01)

    lancs = fin_svc.listar_lancamentos(tipo="PAGAR", origem_modulo="COMPRAS")
    lanc_compra = next(l for l in lancs if l["id"] == rec["lancamento_financeiro_id"])
    assert float(lanc_compra["valor_original"]) == pytest.approx(2100.0, abs=0.01)
    assert lanc_compra["status"] == "PENDENTE"

    with pytest.raises(RegraNegocioError, match="já foi recebido"):
        cmp_svc.receber_compra(compra["id"], usuario_email=TEST_USER)

def test_fluxo_completo_operacional_torra_estoque_financeiro(erp_db):
    pa = next(p for p in cad_svc.listar_produtos(tipo="PRODUTO_ACABADO") if p["sku"] == "PA-BOURB-250G")
    gv = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["sku"] == "INS-GV-BOURBON")
    emb = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["sku"] == "INS-EMB-250")

    est_gv_antes = float(gv["estoque_atual"])
    est_emb_antes = float(emb["estoque_atual"])
    est_pa_antes = float(pa["estoque_atual"])

    op = op_svc.criar_ordem_producao(
        produto_acabado_id=int(pa["id"]),
        perfil_torra="MEDIA",
        moagem="GRAOS",
        quantidade_planejada=40.0,
        insumos=[
            {"insumo_id": int(gv["id"]), "quantidade_planejada": 12.5},
            {"insumo_id": int(emb["id"]), "quantidade_planejada": 40.0},
        ],
        usuario_email=TEST_USER,
        observacoes="Torra teste integração",
    )

    ini = op_svc.iniciar_ordem_producao(op["id"], usuario_email=TEST_USER)
    assert ini["peso_grao_verde_kg"] == pytest.approx(12.5, abs=0.001)
    assert ini["custo_insumos"] > 0

    gv_mid = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["id"] == gv["id"])
    emb_mid = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["id"] == emb["id"])
    assert float(gv_mid["estoque_atual"]) == pytest.approx(est_gv_antes - 12.5, abs=0.001)
    assert float(emb_mid["estoque_atual"]) == pytest.approx(est_emb_antes - 40.0, abs=0.001)

    with pytest.raises(RegraNegocioError, match="não pode ser superior"):
        op_svc.concluir_ordem_producao(op["id"], 40.0, 15.0, 100.0, TEST_USER)

    conc = op_svc.concluir_ordem_producao(op["id"], 40.0, 10.0, 90.0, TEST_USER)
    assert conc["perda_torra_percentual"] == pytest.approx(20.0, abs=0.01)
    assert conc["lancamento_financeiro_id"] is not None

    pa_pos = next(p for p in cad_svc.listar_produtos(tipo="PRODUTO_ACABADO") if p["id"] == pa["id"])
    assert float(pa_pos["estoque_atual"]) == pytest.approx(est_pa_antes + 40.0, abs=0.001)

def test_cancelamento_op_em_producao_estorna_estoque(erp_db):
    pa = next(p for p in cad_svc.listar_produtos(tipo="PRODUTO_ACABADO") if p["sku"] == "PA-BOURB-250G")
    gv = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["sku"] == "INS-GV-BOURBON")
    est_antes = float(gv["estoque_atual"])

    op = op_svc.criar_ordem_producao(
        produto_acabado_id=int(pa["id"]),
        perfil_torra="CLARA",
        moagem="GRAOS",
        quantidade_planejada=20.0,
        insumos=[{"insumo_id": int(gv["id"]), "quantidade_planejada": 6.0}],
        usuario_email=TEST_USER,
    )
    op_svc.iniciar_ordem_producao(op["id"], TEST_USER)
    op_svc.cancelar_ordem_producao(op["id"], TEST_USER, motivo="Defeito no torrador")

    gv_pos = next(p for p in cad_svc.listar_produtos(tipo="INSUMO") if p["id"] == gv["id"])
    assert float(gv_pos["estoque_atual"]) == pytest.approx(est_antes, abs=0.001)

def test_fluxo_completo_vendas_estoque_financeiro_estorno(erp_db):
    cli = cad_svc.listar_clientes(apenas_ativos=True)[0]
    pa = next(p for p in cad_svc.listar_produtos(tipo="PRODUTO_ACABADO") if p["sku"] == "PA-BOURB-250G")
    est_antes = float(pa["estoque_atual"])

    vnd = vnd_svc.criar_venda(
        cliente_id=int(cli["id"]),
        canal_venda="B2B_ATACADO",
        itens=[{"produto_id": int(pa["id"]), "quantidade": 10.0, "preco_unitario": 35.0}],
        usuario_email=TEST_USER,
        forma_pagamento="BOLETO",
        prazo_pagamento_dias=15,
        desconto_valor=20.0,
    )
    assert vnd["valor_total"] == pytest.approx(330.0, abs=0.01)

    fat = vnd_svc.faturar_venda(vnd["id"], usuario_email=TEST_USER, liquidar_imediato=False)
    assert fat["custo_total_mercadoria"] > 0
    assert fat["margem_bruta"] == pytest.approx(330.0 - fat["custo_total_mercadoria"], abs=0.01)

    pa_pos = next(p for p in cad_svc.listar_produtos(tipo="PRODUTO_ACABADO") if p["id"] == pa["id"])
    assert float(pa_pos["estoque_atual"]) == pytest.approx(est_antes - 10.0, abs=0.001)

    comp = vnd_svc.gerar_comprovante_texto(vnd["id"])
    assert vnd["numero_venda"] in comp
    assert "COMPROVANTE DE OPERAÇÃO" in comp

    liq1 = fin_svc.liquidar_lancamento(fat["lancamento_financeiro_id"], 130.0, "PIX", TEST_USER)
    assert liq1["novo_status"] == "PARCIAL"
    assert liq1["saldo_restante"] == pytest.approx(200.0, abs=0.01)

    with pytest.raises(RegraNegocioError, match="recebimento liquidado"):
        vnd_svc.cancelar_venda(vnd["id"], TEST_USER)

    liq2 = fin_svc.liquidar_lancamento(fat["lancamento_financeiro_id"], 200.0, "PIX", TEST_USER)
    assert liq2["novo_status"] == "LIQUIDADO"
    assert liq2["saldo_restante"] == pytest.approx(0.0, abs=0.01)

    vnd_estouro = vnd_svc.criar_venda(
        cliente_id=int(cli["id"]),
        canal_venda="LOJA_FISICA",
        itens=[{"produto_id": int(pa["id"]), "quantidade": 9999.0, "preco_unitario": 35.0}],
        usuario_email=TEST_USER,
        prazo_pagamento_dias=0,
    )
    with pytest.raises(RegraNegocioError, match="Estoque insuficiente"):
        vnd_svc.faturar_venda(vnd_estouro["id"], TEST_USER, liquidar_imediato=True)

    vnd_est = vnd_svc.criar_venda(
        cliente_id=int(cli["id"]),
        canal_venda="B2B_ATACADO",
        itens=[{"produto_id": int(pa["id"]), "quantidade": 5.0, "preco_unitario": 35.0}],
        usuario_email=TEST_USER,
        prazo_pagamento_dias=15,
    )
    fat_est = vnd_svc.faturar_venda(vnd_est["id"], TEST_USER, liquidar_imediato=False)
    vnd_svc.cancelar_venda(vnd_est["id"], TEST_USER, motivo="Cliente desistiu")

    pa_final = next(p for p in cad_svc.listar_produtos(tipo="PRODUTO_ACABADO") if p["id"] == pa["id"])
    assert float(pa_final["estoque_atual"]) == pytest.approx(est_antes - 10.0, abs=0.001)
    lanc_est = next(
        l for l in fin_svc.listar_lancamentos(tipo="RECEBER") if l["id"] == fat_est["lancamento_financeiro_id"]
    )
    assert lanc_est["status"] == "CANCELADO"

def test_fluxo_caixa_e_visao_operacional(erp_db):
    cat_desp = cad_svc.listar_categorias_financeiras(tipo="DESPESA")[0]
    lid = fin_svc.criar_lancamento_manual(
        tipo="PAGAR",
        categoria_financeira_id=int(cat_desp["id"]),
        descricao="Despesa teste energia",
        valor_original=350.0,
        data_vencimento=date.today() + timedelta(days=5),
        usuario_email=TEST_USER,
        liquidar_agora=True,
    )
    assert lid > 0

    fluxo = fin_svc.listar_fluxo_caixa_realizado()
    assert len(fluxo) >= 1

    visao = ov_svc.obter_visao_operacional()
    assert visao["produtos_ativos"] >= 10
    assert "saldo_caixa" in visao["financeiro"]

def test_regras_negocio_limite_credito_ajuste_e_soft_delete(erp_db):
    cli_id = cad_svc.criar_cliente(
        nome="Cafeteria Limite Baixo",
        segmento="B2B_CAFETERIA",
        documento="99.888.777/0001-66",
        email="teste@limite.com",
        telefone="(87) 99999-0000",
        cidade="Garanhuns",
        estado="PE",
        limite_credito=100.0,
        usuario_email=TEST_USER,
    )
    pa = next(p for p in cad_svc.listar_produtos(tipo="PRODUTO_ACABADO") if p["sku"] == "PA-BOURB-250G")
    vnd = vnd_svc.criar_venda(
        cliente_id=cli_id,
        canal_venda="B2B_ATACADO",
        itens=[{"produto_id": int(pa["id"]), "quantidade": 5.0, "preco_unitario": 40.0}],
        usuario_email=TEST_USER,
        prazo_pagamento_dias=15,
    )
    with pytest.raises(RegraNegocioError, match="Limite de crédito excedido"):
        vnd_svc.faturar_venda(vnd["id"], TEST_USER, liquidar_imediato=False)

    fat = vnd_svc.faturar_venda(vnd["id"], TEST_USER, liquidar_imediato=True)
    assert fat["liquidado"] is True

    with pytest.raises(RegraNegocioError, match="justificativa"):
        est_svc.registrar_ajuste_inventario(int(pa["id"]), "ENTRADA", 1.0, "abc", TEST_USER)

    cats = cad_svc.listar_categorias_produto(apenas_ativas=True)
    locs = cad_svc.listar_localizacoes(apenas_ativas=True)
    ins_id = cad_svc.criar_produto(
        sku="INS-SOFT-DEL",
        nome="Insumo Teste Soft Delete",
        tipo="INSUMO",
        categoria_id=cats[0]["id"],
        localizacao_id=locs[0]["id"],
        unidade_medida="un",
        peso_unitario_kg=0.1,
        custo_medio=5.0,
        preco_venda=0.0,
        estoque_minimo=1.0,
        usuario_email=TEST_USER,
    )
    est_svc.registrar_ajuste_inventario(ins_id, "ENTRADA", 2.0, "Entrada inicial de teste", TEST_USER, custo_unitario=5.0)
    with pytest.raises(RegraNegocioError, match="saldo em estoque"):
        cad_svc.remover_ou_inativar_produto(ins_id)

    est_svc.registrar_ajuste_inventario(ins_id, "SAIDA", 2.0, "Baixa para zerar saldo", TEST_USER)
    acao = cad_svc.remover_ou_inativar_produto(ins_id)
    assert acao == "INATIVADO"

