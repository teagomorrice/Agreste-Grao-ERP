from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import Engine, text

from src.config import SQL_DIR
from src.database.connection import get_engine

def _adapt_postgres_ddl_for_sqlite(ddl: str) -> str:
    adapted = re.sub(r"\bBIGSERIAL\s+PRIMARY\s+KEY\b", "INTEGER PRIMARY KEY AUTOINCREMENT", ddl, flags=re.I)
    adapted = re.sub(r"\bTIMESTAMPTZ\b", "TIMESTAMP", adapted, flags=re.I)
    adapted = re.sub(r"\bNOW\(\)", "CURRENT_TIMESTAMP", adapted, flags=re.I)
    adapted = re.sub(r"\bBOOLEAN\b", "INTEGER", adapted, flags=re.I)
    adapted = re.sub(r"\bDEFAULT\s+TRUE\b", "DEFAULT 1", adapted, flags=re.I)
    adapted = re.sub(r"\bDEFAULT\s+FALSE\b", "DEFAULT 0", adapted, flags=re.I)
    adapted = re.sub(
        r"CREATE\s+OR\s+REPLACE\s+VIEW\s+(\w+)\s+AS",
        r"DROP VIEW IF EXISTS \1;\nCREATE VIEW \1 AS",
        adapted,
        flags=re.I,
    )
    return adapted

def apply_schema(engine: Optional[Engine] = None) -> None:
    eng = engine or get_engine()
    schema_sql = (SQL_DIR / "001_schema.sql").read_text(encoding="utf-8")

    raw_conn = eng.raw_connection()
    try:
        if eng.dialect.name == "postgresql":
            with raw_conn.cursor() as cur:
                cur.execute(schema_sql)
            raw_conn.commit()
        else:
            sqlite_sql = _adapt_postgres_ddl_for_sqlite(schema_sql)
            raw_conn.executescript(sqlite_sql)
            raw_conn.commit()
    finally:
        raw_conn.close()

def apply_seed_demo(engine: Optional[Engine] = None) -> None:
    eng = engine or get_engine()

    if eng.dialect.name == "postgresql":
        seed_sql = (SQL_DIR / "002_seed_demo.sql").read_text(encoding="utf-8")
        raw_conn = eng.raw_connection()
        try:
            with raw_conn.cursor() as cur:
                cur.execute(seed_sql)
            raw_conn.commit()
        finally:
            raw_conn.close()
        return

    _seed_sqlite_demo(eng)

def _seed_sqlite_demo(eng: Engine) -> None:
    with eng.begin() as conn:
        exists = conn.execute(text("SELECT COUNT(*) FROM categorias_produto")).scalar()
        if exists and exists > 0:
            return

        now = datetime.now(timezone.utc)
        today = date.today()
        sys_user = "sistema@agrestegrao.com.br"

        conn.execute(
            text(
                "INSERT INTO usuarios (email, nome, perfil, ativo, ultimo_acesso, criado_em, atualizado_em) "
                "VALUES (:email, :nome, 'ADMIN', 1, :now, :now, :now)"
            ),
            {"email": sys_user, "nome": "Sistema Agreste Grão", "now": now},
        )

        categorias = [
            ("Café Verde (Grão Cru)", "INSUMO", "Lotes de café arábica verde"),
            ("Embalagens e Rótulos", "INSUMO", "Embalagens kraft valvuladas e rótulos"),
            ("Café Torrado em Grãos", "PRODUTO_ACABADO", "Cafés especiais torrados em grãos"),
            ("Café Torrado e Moído", "PRODUTO_ACABADO", "Cafés artesanais moídos"),
            ("Linhas Especiais e Microlotes", "PRODUTO_ACABADO", "Edições sazonais >86 pts SCA"),
        ]
        cat_ids = {}
        for nome, tipo, desc in categorias:
            cid = conn.execute(
                text(
                    "INSERT INTO categorias_produto (nome, tipo_padrao, descricao, ativo, criado_em, atualizado_em) "
                    "VALUES (:n, :t, :d, 1, :now, :now) RETURNING id"
                ),
                {"n": nome, "t": tipo, "d": desc, "now": now},
            ).scalar_one()
            cat_ids[nome] = cid

        locs = [
            ("DEP-GV", "Depósito de Grãos Verdes", "Armazenamento climatizado de sacas"),
            ("DEP-EMB", "Almoxarifado de Embalagens", "Embalagens valvuladas e rótulos"),
            ("AREA-TORRA", "Área de Torra e Descanso", "Silos pós-torra e moagem"),
            ("DEP-PA", "Câmara de Produtos Acabados", "Produtos finais prontos para faturamento"),
        ]
        loc_ids = {}
        for cod, nome, desc in locs:
            lid = conn.execute(
                text(
                    "INSERT INTO localizacoes_estoque (codigo, nome, descricao, ativo, criado_em, atualizado_em) "
                    "VALUES (:c, :n, :d, 1, :now, :now) RETURNING id"
                ),
                {"c": cod, "n": nome, "d": desc, "now": now},
            ).scalar_one()
            loc_ids[cod] = lid

        cat_fins = [
            ("Venda de Café B2B (Atacado)", "RECEITA", "Pedidos B2B"),
            ("Venda de Café Varejo / E-commerce", "RECEITA", "Vendas diretas e assinatura"),
            ("Outras Receitas Operacionais", "RECEITA", "Serviços de torra e eventos"),
            ("Compra de Matéria-Prima e Insumos", "DESPESA", "Café verde e embalagens"),
            ("Custo Operacional de Torra e Produção", "DESPESA", "Gás, energia e mão de obra"),
            ("Despesas Administrativas e Aluguel", "DESPESA", "Aluguel e despesas fixas"),
            ("Logística e Frete", "DESPESA", "Entregas e envios"),
            ("Marketing e Comercial", "DESPESA", "Campanhas e amostras"),
        ]
        fin_cat_ids = {}
        for nome, tipo, desc in cat_fins:
            fcid = conn.execute(
                text(
                    "INSERT INTO categorias_financeiras (nome, tipo, descricao, ativo, criado_em) "
                    "VALUES (:n, :t, :d, 1, :now) RETURNING id"
                ),
                {"n": nome, "t": tipo, "d": desc, "now": now},
            ).scalar_one()
            fin_cat_ids[nome] = fcid

        fornecedores = [
            ("Fazenda Serra Alta Cafés Ltda", "Fazenda Serra Alta", "12.345.678/0001-90", "comercial@serraaltacafes.com.br", "(87) 3761-2200", "Garanhuns", "PE", 3),
            ("Cooperativa Cafeicultores da Mantiqueira", "CoopMantiqueira", "23.456.789/0001-81", "vendas@coopmantiqueira.com.br", "(35) 3692-4410", "Carmo de Minas", "MG", 10),
            ("Sítio Brejo Novo Orgânicos ME", "Sítio Brejo Novo", "34.567.890/0001-72", "contato@brejonovocafe.com.br", "(87) 99122-3344", "Taquaritinga do Norte", "PE", 4),
            ("Nordeste Embalagens Flexíveis S.A.", "Nordeste Pack", "45.678.901/0001-63", "pedidos@nordestepack.com.br", "(81) 3341-9988", "Recife", "PE", 6),
        ]
        forn_ids = {}
        for rs, nf, doc, em, tel, cid, uf, pr in fornecedores:
            fid = conn.execute(
                text(
                    "INSERT INTO fornecedores (razao_social, nome_fantasia, documento, email, telefone, cidade, estado, prazo_entrega_dias, ativo, criado_por, criado_em, atualizado_em) "
                    "VALUES (:rs, :nf, :doc, :em, :tel, :cid, :uf, :pr, 1, :u, :now, :now) RETURNING id"
                ),
                {"rs": rs, "nf": nf, "doc": doc, "em": em, "tel": tel, "cid": cid, "uf": uf, "pr": pr, "u": sys_user, "now": now},
            ).scalar_one()
            forn_ids[nf] = fid

        clientes = [
            ("Cafeteria Dom Pedro Especial", "B2B_CAFETERIA", "51.111.222/0001-10", "compras@cafeteriadompedro.com.br", "(87) 3762-1100", "Garanhuns", "PE", 8000.0),
            ("Empório Boa Vista Gourmet", "B2B_MERCADO", "52.222.333/0001-21", "estoque@emporioboavista.com.br", "(81) 3222-4500", "Recife", "PE", 15000.0),
            ("Bistrô Sabor do Agreste", "B2B_RESTAURANTE", "53.333.444/0001-32", "gerencia@bistrosabordoagreste.com.br", "(87) 3761-8890", "Garanhuns", "PE", 5000.0),
            ("Café & Prosa Caruaru", "B2B_CAFETERIA", "54.444.555/0001-43", "contato@cafeeprosa.com.br", "(81) 3721-3300", "Caruaru", "PE", 10000.0),
            ("Mariana Albuquerque (Clube Assinatura)", "B2C_VAREJO", "111.222.333-44", "mariana.albuquerque@email.com", "(87) 99811-2200", "Garanhuns", "PE", 1000.0),
        ]
        cli_ids = {}
        for nm, seg, doc, em, tel, cid, uf, lim in clientes:
            clid = conn.execute(
                text(
                    "INSERT INTO clientes (nome, segmento, documento, email, telefone, cidade, estado, limite_credito, ativo, criado_por, criado_em, atualizado_em) "
                    "VALUES (:nm, :seg, :doc, :em, :tel, :cid, :uf, :lim, 1, :u, :now, :now) RETURNING id"
                ),
                {"nm": nm, "seg": seg, "doc": doc, "em": em, "tel": tel, "cid": cid, "uf": uf, "lim": lim, "u": sys_user, "now": now},
            ).scalar_one()
            cli_ids[nm] = clid

        produtos = [
            ("INS-GV-BOURBON", "Café Verde Arábica Bourbon Amarelo (kg)", "INSUMO", "Café Verde (Grão Cru)", "DEP-GV", "kg", 1.0, 34.0, 0.0, 145.0, 60.0),
            ("INS-GV-CATUAI", "Café Verde Arábica Catuaí Vermelho (kg)", "INSUMO", "Café Verde (Grão Cru)", "DEP-GV", "kg", 1.0, 29.5, 0.0, 180.0, 80.0),
            ("INS-GV-ORG", "Café Verde Orgânico Brejo Novo (kg)", "INSUMO", "Café Verde (Grão Cru)", "DEP-GV", "kg", 1.0, 41.0, 0.0, 42.0, 45.0),
            ("INS-EMB-250", "Embalagem Kraft Valvulada 250g", "INSUMO", "Embalagens e Rótulos", "DEP-EMB", "un", 0.02, 1.85, 0.0, 420.0, 150.0),
            ("INS-EMB-1000", "Embalagem Kraft Valvulada 1kg", "INSUMO", "Embalagens e Rótulos", "DEP-EMB", "un", 0.045, 3.1, 0.0, 160.0, 60.0),
            ("INS-ROT-PAD", "Rótulo Adesivo Artesanal Padrão", "INSUMO", "Embalagens e Rótulos", "DEP-EMB", "un", 0.005, 0.45, 0.0, 580.0, 200.0),
            ("PA-BOURB-250G", "Café Bourbon Amarelo Torra Média 250g (Grãos)", "PRODUTO_ACABADO", "Café Torrado em Grãos", "DEP-PA", "pct", 0.25, 14.2034, 34.90, 92.0, 35.0),
            ("PA-CATU-250M", "Café Catuaí Vermelho Torra Média 250g (Moído)", "PRODUTO_ACABADO", "Café Torrado e Moído", "DEP-PA", "pct", 0.25, 12.5982, 29.90, 118.0, 40.0),
            ("PA-ESPR-1KG", "Blend Espresso Agreste Torra Média-Escura 1kg (Grãos)", "PRODUTO_ACABADO", "Café Torrado em Grãos", "DEP-PA", "pct", 1.0, 46.80, 98.00, 44.0, 20.0),
            ("PA-MICR-250G", "Microlote Orgânico Brejo Novo Torra Clara 250g (Grãos)", "PRODUTO_ACABADO", "Linhas Especiais e Microlotes", "DEP-PA", "pct", 0.25, 17.50, 46.00, 14.0, 25.0),
        ]
        prod_ids = {}
        for sku, nm, tp, cat, loc, un, peso, cm, pv, est, emin in produtos:
            pid = conn.execute(
                text(
                    "INSERT INTO produtos (sku, nome, tipo, categoria_id, localizacao_id, unidade_medida, peso_unitario_kg, custo_medio, preco_venda, estoque_atual, estoque_minimo, ativo, criado_por, criado_em, atualizado_em) "
                    "VALUES (:sku, :nm, :tp, :cid, :lid, :un, :peso, :cm, :pv, :est, :emin, 1, :u, :now, :now) RETURNING id"
                ),
                {
                    "sku": sku, "nm": nm, "tp": tp, "cid": cat_ids[cat], "lid": loc_ids[loc],
                    "un": un, "peso": peso, "cm": cm, "pv": pv, "est": est, "emin": emin,
                    "u": sys_user, "now": now,
                },
            ).scalar_one()
            prod_ids[sku] = pid

        cmp_id = conn.execute(
            text(
                "INSERT INTO compras (numero_pedido, fornecedor_id, data_pedido, data_previsao_entrega, data_recebimento, status, forma_pagamento, prazo_pagamento_dias, valor_frete, valor_total, observacoes, criado_por, criado_em, atualizado_em) "
                "VALUES ('CMP-2026-0001', :fid, :dp, :dpe, :dr, 'RECEBIDA', 'BOLETO', 30, 180.0, 6980.0, 'Safra inicial Bourbon', :u, :dt, :dt) RETURNING id"
            ),
            {
                "fid": forn_ids["Fazenda Serra Alta"],
                "dp": today - timedelta(days=45),
                "dpe": today - timedelta(days=42),
                "dr": now - timedelta(days=42),
                "u": sys_user,
                "dt": now - timedelta(days=45),
            },
        ).scalar_one()
        conn.execute(
            text("INSERT INTO compras_itens (compra_id, produto_id, quantidade, custo_unitario, subtotal) VALUES (:c, :p, 200.0, 34.0, 6800.0)"),
            {"c": cmp_id, "p": prod_ids["INS-GV-BOURBON"]},
        )
        conn.execute(
            text(
                "INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, lote, observacao, criado_por, criado_em) "
                "VALUES (:p, :l, 'ENTRADA_COMPRA', 'ENTRADA', 200.0, 34.0, 0.0, 200.0, 'COMPRAS', :cid, 'SAFRA-26A', 'Recebimento CMP-2026-0001', :u, :dt)"
            ),
            {"p": prod_ids["INS-GV-BOURBON"], "l": loc_ids["DEP-GV"], "cid": cmp_id, "u": sys_user, "dt": now - timedelta(days=42)},
        )
        fin_p = conn.execute(
            text(
                "INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, fornecedor_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em, atualizado_em) "
                "VALUES ('PAGAR', :cf, 'Compra CMP-2026-0001 - Fazenda Serra Alta', :fid, 'COMPRAS', :cid, :dc, :dv, 6980.0, 6980.0, 'LIQUIDADO', 'BOLETO', :u, :dt, :dt) RETURNING id"
            ),
            {
                "cf": fin_cat_ids["Compra de Matéria-Prima e Insumos"],
                "fid": forn_ids["Fazenda Serra Alta"],
                "cid": cmp_id,
                "dc": today - timedelta(days=42),
                "dv": today - timedelta(days=12),
                "u": sys_user,
                "dt": now - timedelta(days=42),
            },
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em) "
                "VALUES (:lid, :dt, 6980.0, 'BOLETO', 'Conta Corrente Principal', 'Pagamento pontual', :u, :dt)"
            ),
            {"lid": fin_p, "dt": now - timedelta(days=12), "u": sys_user},
        )

        vnd_id = conn.execute(
            text(
                "INSERT INTO vendas (numero_venda, cliente_id, canal_venda, data_venda, status, forma_pagamento, prazo_pagamento_dias, desconto_valor, valor_subtotal, valor_total, custo_total_mercadoria, observacoes, criado_por, criado_em, atualizado_em) "
                "VALUES ('VND-2026-0001', :cid, 'B2B_ATACADO', :dt, 'FATURADA', 'BOLETO', 15, 0.0, 3696.0, 3696.0, 1604.0, 'Pedido mensal Cafeteria Dom Pedro', :u, :dt, :dt) RETURNING id"
            ),
            {"cid": cli_ids["Cafeteria Dom Pedro Especial"], "dt": now - timedelta(days=20), "u": sys_user},
        ).scalar_one()
        conn.execute(
            text("INSERT INTO vendas_itens (venda_id, produto_id, quantidade, preco_unitario, custo_unitario_momento, subtotal) VALUES (:v, :p, 50.0, 34.90, 14.2034, 1745.0)"),
            {"v": vnd_id, "p": prod_ids["PA-BOURB-250G"]},
        )
        fin_r = conn.execute(
            text(
                "INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, cliente_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em, atualizado_em) "
                "VALUES ('RECEBER', :cf, 'Venda VND-2026-0001 - Cafeteria Dom Pedro', :clid, 'VENDAS', :vid, :dc, :dv, 3696.0, 3696.0, 'LIQUIDADO', 'BOLETO', :u, :dt, :dt) RETURNING id"
            ),
            {
                "cf": fin_cat_ids["Venda de Café B2B (Atacado)"],
                "clid": cli_ids["Cafeteria Dom Pedro Especial"],
                "vid": vnd_id,
                "dc": today - timedelta(days=20),
                "dv": today - timedelta(days=5),
                "u": sys_user,
                "dt": now - timedelta(days=20),
            },
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em) "
                "VALUES (:lid, :dt, 3696.0, 'BOLETO', 'Conta Corrente Principal', 'Liquidado no vencimento', :u, :dt)"
            ),
            {"lid": fin_r, "dt": now - timedelta(days=5), "u": sys_user},
        )
