-- AGRESTE GRÃO ERP - Torrefação & Distribuidora de Café Artesanal
-- Migration 002: Carga Inicial Coerente (Dados Mestres + Histórico Operacional)
-- Compatível com PostgreSQL / Supabase (idempotente via verificação inicial)

-- 1. Usuário sistema inicial
INSERT INTO usuarios (email, nome, perfil, ativo)
VALUES ('sistema@agrestegrao.com.br', 'Sistema Agreste Grão', 'ADMIN', TRUE)
ON CONFLICT (email) DO NOTHING;

-- 2. Categorias de Produto
INSERT INTO categorias_produto (nome, tipo_padrao, descricao) VALUES
('Café Verde (Grão Cru)', 'INSUMO', 'Lotes de café arábica verde adquiridos de produtores regionais e mineiros'),
('Embalagens e Rótulos', 'INSUMO', 'Embalagens kraft com válvula desgaseificadora, caixas e rótulos adesivos'),
('Café Torrado em Grãos', 'PRODUTO_ACABADO', 'Cafés especiais torrados em grãos inteiros'),
('Café Torrado e Moído', 'PRODUTO_ACABADO', 'Cafés artesanais moídos para coado ou espresso'),
('Linhas Especiais e Microlotes', 'PRODUTO_ACABADO', 'Edições sazonais de pontuação superior a 86 pontos SCA')
ON CONFLICT (nome) DO NOTHING;

-- 3. Localizações de Estoque
INSERT INTO localizacoes_estoque (codigo, nome, descricao) VALUES
('DEP-GV', 'Depósito de Grãos Verdes', 'Armazenamento climatizado de sacas de café cru'),
('DEP-EMB', 'Almoxarifado de Embalagens', 'Embalagens valvuladas, caixas master e etiquetas'),
('AREA-TORRA', 'Área de Torra e Descanso', 'Silos de descanso pós-torra e moagem'),
('DEP-PA', 'Câmara de Produtos Acabados', 'Produtos finais embalados prontos para faturamento')
ON CONFLICT (codigo) DO NOTHING;

-- 4. Categorias Financeiras (Plano de Contas)
INSERT INTO categorias_financeiras (nome, tipo, descricao) VALUES
('Venda de Café B2B (Atacado)', 'RECEITA', 'Faturamento de pedidos para cafeterias, mercados e restaurantes'),
('Venda de Café Varejo / E-commerce', 'RECEITA', 'Vendas diretas na loja, site e clube de assinatura'),
('Outras Receitas Operacionais', 'RECEITA', 'Serviços de torra sob demanda e eventos'),
('Compra de Matéria-Prima e Insumos', 'DESPESA', 'Aquisição de café verde, embalagens e rótulos'),
('Custo Operacional de Torra e Produção', 'DESPESA', 'Gás, energia elétrica do torrador e mão de obra direta de lote'),
('Despesas Administrativas e Aluguel', 'DESPESA', 'Aluguel do galpão, internet, contabilidade e software'),
('Logística e Frete', 'DESPESA', 'Entregas regionais e envios de pedidos'),
('Marketing e Comercial', 'DESPESA', 'Amostras, feiras e campanhas digitais')
ON CONFLICT (nome) DO NOTHING;

-- 5. Fornecedores
INSERT INTO fornecedores (razao_social, nome_fantasia, documento, email, telefone, cidade, estado, prazo_entrega_dias) VALUES
('Fazenda Serra Alta Cafés Ltda', 'Fazenda Serra Alta', '12.345.678/0001-90', 'comercial@serraaltacafes.com.br', '(87) 3761-2200', 'Garanhuns', 'PE', 3),
('Cooperativa Cafeicultores da Mantiqueira', 'CoopMantiqueira', '23.456.789/0001-81', 'vendas@coopmantiqueira.com.br', '(35) 3692-4410', 'Carmo de Minas', 'MG', 10),
('Sítio Brejo Novo Orgânicos ME', 'Sítio Brejo Novo', '34.567.890/0001-72', 'contato@brejonovocafe.com.br', '(87) 99122-3344', 'Taquaritinga do Norte', 'PE', 4),
('Nordeste Embalagens Flexíveis S.A.', 'Nordeste Pack', '45.678.901/0001-63', 'pedidos@nordestepack.com.br', '(81) 3341-9988', 'Recife', 'PE', 6)
ON CONFLICT (documento) DO NOTHING;

-- 6. Clientes
INSERT INTO clientes (nome, segmento, documento, email, telefone, cidade, estado, limite_credito) VALUES
('Cafeteria Dom Pedro Especial', 'B2B_CAFETERIA', '51.111.222/0001-10', 'compras@cafeteriadompedro.com.br', '(87) 3762-1100', 'Garanhuns', 'PE', 8000.00),
('Empório Boa Vista Gourmet', 'B2B_MERCADO', '52.222.333/0001-21', 'estoque@emporioboavista.com.br', '(81) 3222-4500', 'Recife', 'PE', 15000.00),
('Bistrô Sabor do Agreste', 'B2B_RESTAURANTE', '53.333.444/0001-32', 'gerencia@bistrosabordoagreste.com.br', '(87) 3761-8890', 'Garanhuns', 'PE', 5000.00),
('Café & Prosa Caruaru', 'B2B_CAFETERIA', '54.444.555/0001-43', 'contato@cafeeprosa.com.br', '(81) 3721-3300', 'Caruaru', 'PE', 10000.00),
('Mercadinho Central Suíça Pernambucana', 'B2B_MERCADO', '55.555.666/0001-54', 'compras@mercadinhocentral.com.br', '(87) 3762-7740', 'Garanhuns', 'PE', 12000.00),
('Mariana Albuquerque (Clube Assinatura)', 'B2C_VAREJO', '111.222.333-44', 'mariana.albuquerque@email.com', '(87) 99811-2200', 'Garanhuns', 'PE', 1000.00),
('Lucas Ferreira (Varejo Direto)', 'B2C_VAREJO', '222.333.444-55', 'lucas.ferreira@email.com', '(81) 99744-5511', 'Recife', 'PE', 1000.00)
ON CONFLICT (documento) DO NOTHING;

-- 7. Produtos (Insumos e Produtos Acabados)
INSERT INTO produtos (sku, nome, tipo, categoria_id, localizacao_id, unidade_medida, peso_unitario_kg, custo_medio, preco_venda, estoque_atual, estoque_minimo)
VALUES
(
    'INS-GV-BOURBON', 'Café Verde Arábica Bourbon Amarelo (kg)', 'INSUMO',
    (SELECT id FROM categorias_produto WHERE nome = 'Café Verde (Grão Cru)'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-GV'),
    'kg', 1.0000, 34.0000, 0.00, 145.000, 60.000
),
(
    'INS-GV-CATUAI', 'Café Verde Arábica Catuaí Vermelho (kg)', 'INSUMO',
    (SELECT id FROM categorias_produto WHERE nome = 'Café Verde (Grão Cru)'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-GV'),
    'kg', 1.0000, 29.5000, 0.00, 180.000, 80.000
),
(
    'INS-GV-ORG', 'Café Verde Orgânico Brejo Novo (kg)', 'INSUMO',
    (SELECT id FROM categorias_produto WHERE nome = 'Café Verde (Grão Cru)'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-GV'),
    'kg', 1.0000, 41.0000, 0.00, 42.000, 45.000
),
(
    'INS-EMB-250', 'Embalagem Kraft Valvulada 250g', 'INSUMO',
    (SELECT id FROM categorias_produto WHERE nome = 'Embalagens e Rótulos'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-EMB'),
    'un', 0.0200, 1.8500, 0.00, 148.000, 150.000
),
(
    'INS-EMB-1000', 'Embalagem Kraft Valvulada 1kg', 'INSUMO',
    (SELECT id FROM categorias_produto WHERE nome = 'Embalagens e Rótulos'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-EMB'),
    'un', 0.0450, 3.1000, 0.00, 116.000, 60.000
),
(
    'INS-ROT-PAD', 'Rótulo Adesivo Artesanal Padrão', 'INSUMO',
    (SELECT id FROM categorias_produto WHERE nome = 'Embalagens e Rótulos'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-EMB'),
    'un', 0.0050, 0.4500, 0.00, 264.000, 200.000
),
(
    'PA-BOURB-250G', 'Café Bourbon Amarelo Torra Média 250g (Grãos)', 'PRODUTO_ACABADO',
    (SELECT id FROM categorias_produto WHERE nome = 'Café Torrado em Grãos'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-PA'),
    'pct', 0.2500, 14.2034, 34.90, 92.000, 35.000
),
(
    'PA-CATU-250M', 'Café Catuaí Vermelho Torra Média 250g (Moído)', 'PRODUTO_ACABADO',
    (SELECT id FROM categorias_produto WHERE nome = 'Café Torrado e Moído'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-PA'),
    'pct', 0.2500, 12.5982, 29.90, 118.000, 40.000
),
(
    'PA-ESPR-1KG', 'Blend Espresso Agreste Torra Média-Escura 1kg (Grãos)', 'PRODUTO_ACABADO',
    (SELECT id FROM categorias_produto WHERE nome = 'Café Torrado em Grãos'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-PA'),
    'pct', 1.0000, 46.8000, 98.00, 44.000, 20.000
),
(
    'PA-MICR-250G', 'Microlote Orgânico Brejo Novo Torra Clara 250g (Grãos)', 'PRODUTO_ACABADO',
    (SELECT id FROM categorias_produto WHERE nome = 'Linhas Especiais e Microlotes'),
    (SELECT id FROM localizacoes_estoque WHERE codigo = 'DEP-PA'),
    'pct', 0.2500, 17.5000, 46.00, 14.000, 25.000
)
ON CONFLICT (sku) DO NOTHING;

-- 8. DADOS HISTÓRICOS TRANSACIONAIS (EXECUTADO APENAS SE A BASE ESTIVER LIMPA)
DO $$
DECLARE
    v_forn_serra BIGINT;
    v_forn_mant  BIGINT;
    v_forn_brejo BIGINT;
    v_forn_pack  BIGINT;

    v_cli_dom    BIGINT;
    v_cli_emp    BIGINT;
    v_cli_bist   BIGINT;
    v_cli_prosa  BIGINT;
    v_cli_merc   BIGINT;
    v_cli_mari   BIGINT;

    v_p_bourb_gv BIGINT;
    v_p_catu_gv  BIGINT;
    v_p_org_gv   BIGINT;
    v_p_emb250   BIGINT;
    v_p_emb1000  BIGINT;
    v_p_rot      BIGINT;
    v_p_bourb_pa BIGINT;
    v_p_catu_pa  BIGINT;
    v_p_espr_pa  BIGINT;
    v_p_micr_pa  BIGINT;

    v_loc_gv     BIGINT;
    v_loc_emb    BIGINT;
    v_loc_pa     BIGINT;

    v_cat_rec_b2b BIGINT;
    v_cat_rec_var BIGINT;
    v_cat_des_cmp BIGINT;
    v_cat_des_op  BIGINT;
    v_cat_des_adm BIGINT;

    v_cmp_id     BIGINT;
    v_op_id      BIGINT;
    v_vnd_id     BIGINT;
    v_fin_id     BIGINT;
BEGIN
    IF EXISTS (SELECT 1 FROM compras) OR EXISTS (SELECT 1 FROM vendas) THEN
        RETURN;
    END IF;

    SELECT id INTO v_forn_serra FROM fornecedores WHERE documento = '12.345.678/0001-90';
    SELECT id INTO v_forn_mant  FROM fornecedores WHERE documento = '23.456.789/0001-81';
    SELECT id INTO v_forn_brejo FROM fornecedores WHERE documento = '34.567.890/0001-72';
    SELECT id INTO v_forn_pack  FROM fornecedores WHERE documento = '45.678.901/0001-63';

    SELECT id INTO v_cli_dom    FROM clientes WHERE documento = '51.111.222/0001-10';
    SELECT id INTO v_cli_emp    FROM clientes WHERE documento = '52.222.333/0001-21';
    SELECT id INTO v_cli_bist   FROM clientes WHERE documento = '53.333.444/0001-32';
    SELECT id INTO v_cli_prosa  FROM clientes WHERE documento = '54.444.555/0001-43';
    SELECT id INTO v_cli_merc   FROM clientes WHERE documento = '55.555.666/0001-54';
    SELECT id INTO v_cli_mari   FROM clientes WHERE documento = '111.222.333-44';

    SELECT id INTO v_p_bourb_gv FROM produtos WHERE sku = 'INS-GV-BOURBON';
    SELECT id INTO v_p_catu_gv  FROM produtos WHERE sku = 'INS-GV-CATUAI';
    SELECT id INTO v_p_org_gv   FROM produtos WHERE sku = 'INS-GV-ORG';
    SELECT id INTO v_p_emb250   FROM produtos WHERE sku = 'INS-EMB-250';
    SELECT id INTO v_p_emb1000  FROM produtos WHERE sku = 'INS-EMB-1000';
    SELECT id INTO v_p_rot      FROM produtos WHERE sku = 'INS-ROT-PAD';
    SELECT id INTO v_p_bourb_pa FROM produtos WHERE sku = 'PA-BOURB-250G';
    SELECT id INTO v_p_catu_pa  FROM produtos WHERE sku = 'PA-CATU-250M';
    SELECT id INTO v_p_espr_pa  FROM produtos WHERE sku = 'PA-ESPR-1KG';
    SELECT id INTO v_p_micr_pa  FROM produtos WHERE sku = 'PA-MICR-250G';

    SELECT id INTO v_loc_gv     FROM localizacoes_estoque WHERE codigo = 'DEP-GV';
    SELECT id INTO v_loc_emb    FROM localizacoes_estoque WHERE codigo = 'DEP-EMB';
    SELECT id INTO v_loc_pa     FROM localizacoes_estoque WHERE codigo = 'DEP-PA';

    SELECT id INTO v_cat_rec_b2b FROM categorias_financeiras WHERE nome = 'Venda de Café B2B (Atacado)';
    SELECT id INTO v_cat_rec_var FROM categorias_financeiras WHERE nome = 'Venda de Café Varejo / E-commerce';
    SELECT id INTO v_cat_des_cmp FROM categorias_financeiras WHERE nome = 'Compra de Matéria-Prima e Insumos';
    SELECT id INTO v_cat_des_op  FROM categorias_financeiras WHERE nome = 'Custo Operacional de Torra e Produção';
    SELECT id INTO v_cat_des_adm FROM categorias_financeiras WHERE nome = 'Despesas Administrativas e Aluguel';

    -- COMPRAS HISTÓRICAS (3 meses)
    INSERT INTO compras (numero_pedido, fornecedor_id, data_pedido, data_previsao_entrega, data_recebimento, status, forma_pagamento, prazo_pagamento_dias, valor_frete, valor_total, observacoes, criado_por, criado_em)
    VALUES ('CMP-2026-0001', v_forn_serra, CURRENT_DATE - 75, CURRENT_DATE - 72, NOW() - INTERVAL '72 days', 'RECEBIDA', 'BOLETO', 30, 180.00, 6980.00, 'Compra de safra inicial Bourbon Amarelo', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '75 days')
    RETURNING id INTO v_cmp_id;
    INSERT INTO compras_itens (compra_id, produto_id, quantidade, custo_unitario, subtotal) VALUES (v_cmp_id, v_p_bourb_gv, 200.000, 34.0000, 6800.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, lote, observacao, criado_por, criado_em)
    VALUES (v_p_bourb_gv, v_loc_gv, 'ENTRADA_COMPRA', 'ENTRADA', 200.000, 34.0000, 0.000, 200.000, 'COMPRAS', v_cmp_id, 'SAFRA-26A', 'Recebimento CMP-2026-0001', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '72 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, fornecedor_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('PAGAR', v_cat_des_cmp, 'Compra CMP-2026-0001 - Fazenda Serra Alta', v_forn_serra, 'COMPRAS', v_cmp_id, CURRENT_DATE - 72, CURRENT_DATE - 42, 6980.00, 6980.00, 'LIQUIDADO', 'BOLETO', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '72 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '42 days', 6980.00, 'BOLETO', 'Conta Corrente Principal', 'Pagamento pontual', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '42 days');

    INSERT INTO compras (numero_pedido, fornecedor_id, data_pedido, data_previsao_entrega, data_recebimento, status, forma_pagamento, prazo_pagamento_dias, valor_frete, valor_total, observacoes, criado_por, criado_em)
    VALUES ('CMP-2026-0002', v_forn_mant, CURRENT_DATE - 55, CURRENT_DATE - 45, NOW() - INTERVAL '45 days', 'RECEBIDA', 'TRANSFERENCIA', 30, 320.00, 7695.00, 'Lote Catuaí Vermelho Mantiqueira', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '55 days')
    RETURNING id INTO v_cmp_id;
    INSERT INTO compras_itens (compra_id, produto_id, quantidade, custo_unitario, subtotal) VALUES (v_cmp_id, v_p_catu_gv, 250.000, 29.5000, 7375.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, lote, observacao, criado_por, criado_em)
    VALUES (v_p_catu_gv, v_loc_gv, 'ENTRADA_COMPRA', 'ENTRADA', 250.000, 29.5000, 0.000, 250.000, 'COMPRAS', v_cmp_id, 'MANT-26B', 'Recebimento CMP-2026-0002', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '45 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, fornecedor_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('PAGAR', v_cat_des_cmp, 'Compra CMP-2026-0002 - CoopMantiqueira', v_forn_mant, 'COMPRAS', v_cmp_id, CURRENT_DATE - 45, CURRENT_DATE - 15, 7695.00, 7695.00, 'LIQUIDADO', 'TRANSFERENCIA', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '45 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '15 days', 7695.00, 'TRANSFERENCIA', 'Conta Corrente Principal', 'TED compensada', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '15 days');

    INSERT INTO compras (numero_pedido, fornecedor_id, data_pedido, data_previsao_entrega, data_recebimento, status, forma_pagamento, prazo_pagamento_dias, valor_frete, valor_total, observacoes, criado_por, criado_em)
    VALUES ('CMP-2026-0003', v_forn_pack, CURRENT_DATE - 38, CURRENT_DATE - 32, NOW() - INTERVAL '32 days', 'RECEBIDA', 'BOLETO', 30, 95.00, 2185.00, 'Reposição embalagens 250g, 1kg e rótulos', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '38 days')
    RETURNING id INTO v_cmp_id;
    INSERT INTO compras_itens (compra_id, produto_id, quantidade, custo_unitario, subtotal) VALUES
        (v_cmp_id, v_p_emb250, 600.000, 1.8500, 1110.00),
        (v_cmp_id, v_p_emb1000, 200.000, 3.1000, 620.00),
        (v_cmp_id, v_p_rot, 800.000, 0.4500, 360.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, observacao, criado_por, criado_em) VALUES
        (v_p_emb250, v_loc_emb, 'ENTRADA_COMPRA', 'ENTRADA', 600.000, 1.8500, 0.000, 600.000, 'COMPRAS', v_cmp_id, 'Recebimento CMP-2026-0003', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '32 days'),
        (v_p_emb1000, v_loc_emb, 'ENTRADA_COMPRA', 'ENTRADA', 200.000, 3.1000, 0.000, 200.000, 'COMPRAS', v_cmp_id, 'Recebimento CMP-2026-0003', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '32 days'),
        (v_p_rot, v_loc_emb, 'ENTRADA_COMPRA', 'ENTRADA', 800.000, 0.4500, 0.000, 800.000, 'COMPRAS', v_cmp_id, 'Recebimento CMP-2026-0003', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '32 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, fornecedor_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('PAGAR', v_cat_des_cmp, 'Compra CMP-2026-0003 - Nordeste Pack', v_forn_pack, 'COMPRAS', v_cmp_id, CURRENT_DATE - 32, CURRENT_DATE + 12, 2185.00, 0.00, 'PENDENTE', 'BOLETO', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '32 days');

    INSERT INTO compras (numero_pedido, fornecedor_id, data_pedido, data_previsao_entrega, data_recebimento, status, forma_pagamento, prazo_pagamento_dias, valor_frete, valor_total, observacoes, criado_por, criado_em)
    VALUES ('CMP-2026-0004', v_forn_brejo, CURRENT_DATE - 10, CURRENT_DATE - 6, NOW() - INTERVAL '6 days', 'RECEBIDA', 'PIX', 15, 70.00, 2530.00, 'Microlote Orgânico Brejo Novo', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '10 days')
    RETURNING id INTO v_cmp_id;
    INSERT INTO compras_itens (compra_id, produto_id, quantidade, custo_unitario, subtotal) VALUES (v_cmp_id, v_p_org_gv, 60.000, 41.0000, 2460.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, lote, observacao, criado_por, criado_em)
    VALUES (v_p_org_gv, v_loc_gv, 'ENTRADA_COMPRA', 'ENTRADA', 60.000, 41.0000, 0.000, 60.000, 'COMPRAS', v_cmp_id, 'ORG-26C', 'Recebimento CMP-2026-0004', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '6 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, fornecedor_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('PAGAR', v_cat_des_cmp, 'Compra CMP-2026-0004 - Sítio Brejo Novo', v_forn_brejo, 'COMPRAS', v_cmp_id, CURRENT_DATE - 6, CURRENT_DATE + 9, 2530.00, 0.00, 'PENDENTE', 'PIX', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '6 days');

    -- ORDENS DE PRODUÇÃO / TORRA HISTÓRICAS
    INSERT INTO ordens_producao (codigo_lote, produto_acabado_id, perfil_torra, moagem, quantidade_planejada, quantidade_produzida, peso_grao_verde_kg, peso_torrado_kg, perda_torra_percentual, custo_insumos, custo_operacional, custo_unitario_final, status, data_inicio, data_conclusao, observacoes, criado_por, criado_em)
    VALUES ('OP-2026-0001', v_p_bourb_pa, 'MEDIA', 'GRAOS', 180.000, 176.000, 55.000, 44.000, 20.00, 2274.80, 225.00, 14.2034, 'CONCLUIDA', NOW() - INTERVAL '60 days', NOW() - INTERVAL '59 days', 'Torra padrão Bourbon notas de caramelo', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '60 days')
    RETURNING id INTO v_op_id;
    INSERT INTO ordens_producao_insumos (ordem_producao_id, insumo_id, quantidade_planejada, quantidade_consumida, custo_unitario_momento, subtotal_custo) VALUES
        (v_op_id, v_p_bourb_gv, 55.000, 55.000, 34.0000, 1870.00),
        (v_op_id, v_p_emb250, 176.000, 176.000, 1.8500, 325.60),
        (v_op_id, v_p_rot, 176.000, 176.000, 0.4500, 79.20);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, lote, observacao, criado_por, criado_em) VALUES
        (v_p_bourb_gv, v_loc_gv, 'SAIDA_PRODUCAO', 'SAIDA', 55.000, 34.0000, 200.000, 145.000, 'OPERACIONAL', v_op_id, 'OP-2026-0001', 'Consumo torra OP-2026-0001', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '60 days'),
        (v_p_bourb_pa, v_loc_pa, 'ENTRADA_PRODUCAO', 'ENTRADA', 176.000, 14.2034, 0.000, 176.000, 'OPERACIONAL', v_op_id, 'OP-2026-0001', 'Produção finalizada OP-2026-0001', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '59 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('PAGAR', v_cat_des_op, 'Custo operacional de torra - Lote OP-2026-0001', 'OPERACIONAL', v_op_id, CURRENT_DATE - 59, CURRENT_DATE - 50, 225.00, 225.00, 'LIQUIDADO', 'PIX', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '59 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '50 days', 225.00, 'PIX', 'Conta Corrente Principal', 'Rateio gás/energia lote', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '50 days');

    INSERT INTO ordens_producao (codigo_lote, produto_acabado_id, perfil_torra, moagem, quantidade_planejada, quantidade_produzida, peso_grao_verde_kg, peso_torrado_kg, perda_torra_percentual, custo_insumos, custo_operacional, custo_unitario_final, status, data_inicio, data_conclusao, observacoes, criado_por, criado_em)
    VALUES ('OP-2026-0002', v_p_catu_pa, 'MEDIA', 'MOIDO_COADO', 220.000, 218.000, 70.000, 54.500, 22.14, 2566.40, 180.00, 12.5982, 'CONCLUIDA', NOW() - INTERVAL '40 days', NOW() - INTERVAL '39 days', 'Catuaí moagem média para coador', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '40 days')
    RETURNING id INTO v_op_id;
    INSERT INTO ordens_producao_insumos (ordem_producao_id, insumo_id, quantidade_planejada, quantidade_consumida, custo_unitario_momento, subtotal_custo) VALUES
        (v_op_id, v_p_catu_gv, 70.000, 70.000, 29.5000, 2065.00),
        (v_op_id, v_p_emb250, 218.000, 218.000, 1.8500, 403.30),
        (v_op_id, v_p_rot, 218.000, 218.000, 0.4500, 98.10);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, lote, observacao, criado_por, criado_em) VALUES
        (v_p_catu_gv, v_loc_gv, 'SAIDA_PRODUCAO', 'SAIDA', 70.000, 29.5000, 250.000, 180.000, 'OPERACIONAL', v_op_id, 'OP-2026-0002', 'Consumo torra OP-2026-0002', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '40 days'),
        (v_p_catu_pa, v_loc_pa, 'ENTRADA_PRODUCAO', 'ENTRADA', 218.000, 12.5982, 0.000, 218.000, 'OPERACIONAL', v_op_id, 'OP-2026-0002', 'Produção finalizada OP-2026-0002', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '39 days');

    INSERT INTO ordens_producao (codigo_lote, produto_acabado_id, perfil_torra, moagem, quantidade_planejada, quantidade_produzida, peso_grao_verde_kg, peso_torrado_kg, perda_torra_percentual, custo_insumos, custo_operacional, custo_unitario_final, status, data_inicio, data_conclusao, observacoes, criado_por, criado_em)
    VALUES ('OP-2026-0003', v_p_micr_pa, 'CLARA', 'GRAOS', 60.000, 58.000, 18.000, 14.500, 19.44, 871.40, 143.60, 17.5000, 'CONCLUIDA', NOW() - INTERVAL '5 days', NOW() - INTERVAL '4 days', 'Microlote orgânico perfil sensorial frutado', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '5 days')
    RETURNING id INTO v_op_id;
    INSERT INTO ordens_producao_insumos (ordem_producao_id, insumo_id, quantidade_planejada, quantidade_consumida, custo_unitario_momento, subtotal_custo) VALUES
        (v_op_id, v_p_org_gv, 18.000, 18.000, 41.0000, 738.00),
        (v_op_id, v_p_emb250, 58.000, 58.000, 1.8500, 107.30),
        (v_op_id, v_p_rot, 58.000, 58.000, 0.4500, 26.10);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, lote, observacao, criado_por, criado_em) VALUES
        (v_p_org_gv, v_loc_gv, 'SAIDA_PRODUCAO', 'SAIDA', 18.000, 41.0000, 60.000, 42.000, 'OPERACIONAL', v_op_id, 'OP-2026-0003', 'Consumo torra OP-2026-0003', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '5 days'),
        (v_p_micr_pa, v_loc_pa, 'ENTRADA_PRODUCAO', 'ENTRADA', 58.000, 17.5000, 0.000, 58.000, 'OPERACIONAL', v_op_id, 'OP-2026-0003', 'Produção finalizada OP-2026-0003', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '4 days');

    -- VENDAS HISTÓRICAS FATURADAS (Para série temporal e fluxo financeiro)
    INSERT INTO vendas (numero_venda, cliente_id, canal_venda, data_venda, status, forma_pagamento, prazo_pagamento_dias, desconto_valor, valor_subtotal, valor_total, custo_total_mercadoria, observacoes, criado_por, criado_em)
    VALUES ('VND-2026-0001', v_cli_dom, 'B2B_ATACADO', NOW() - INTERVAL '52 days', 'FATURADA', 'BOLETO', 15, 0.00, 3696.00, 3696.00, 1604.00, 'Pedido mensal Cafeteria Dom Pedro', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '52 days')
    RETURNING id INTO v_vnd_id;
    INSERT INTO vendas_itens (venda_id, produto_id, quantidade, preco_unitario, custo_unitario_momento, subtotal) VALUES
        (v_vnd_id, v_p_bourb_pa, 50.000, 34.90, 14.2000, 1745.00),
        (v_vnd_id, v_p_espr_pa, 20.000, 97.55, 44.7000, 1951.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, observacao, criado_por, criado_em) VALUES
        (v_p_bourb_pa, v_loc_pa, 'SAIDA_VENDA', 'SAIDA', 50.000, 14.2000, 176.000, 126.000, 'VENDAS', v_vnd_id, 'Faturamento VND-2026-0001', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '52 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, cliente_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('RECEBER', v_cat_rec_b2b, 'Venda VND-2026-0001 - Cafeteria Dom Pedro', v_cli_dom, 'VENDAS', v_vnd_id, CURRENT_DATE - 52, CURRENT_DATE - 37, 3696.00, 3696.00, 'LIQUIDADO', 'BOLETO', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '52 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '37 days', 3696.00, 'BOLETO', 'Conta Corrente Principal', 'Liquidado no vencimento', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '37 days');

    INSERT INTO vendas (numero_venda, cliente_id, canal_venda, data_venda, status, forma_pagamento, prazo_pagamento_dias, desconto_valor, valor_subtotal, valor_total, custo_total_mercadoria, observacoes, criado_por, criado_em)
    VALUES ('VND-2026-0002', v_cli_emp, 'B2B_ATACADO', NOW() - INTERVAL '34 days', 'FATURADA', 'BOLETO', 30, 150.00, 5032.00, 4882.00, 2196.00, 'Abastecimento gôndola gourmet Recife', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '34 days')
    RETURNING id INTO v_vnd_id;
    INSERT INTO vendas_itens (venda_id, produto_id, quantidade, preco_unitario, custo_unitario_momento, subtotal) VALUES
        (v_vnd_id, v_p_catu_pa, 100.000, 29.90, 12.6000, 2990.00),
        (v_vnd_id, v_p_espr_pa, 20.000, 102.10, 46.8000, 2042.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, observacao, criado_por, criado_em) VALUES
        (v_p_catu_pa, v_loc_pa, 'SAIDA_VENDA', 'SAIDA', 100.000, 12.6000, 218.000, 118.000, 'VENDAS', v_vnd_id, 'Faturamento VND-2026-0002', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '34 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, cliente_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('RECEBER', v_cat_rec_b2b, 'Venda VND-2026-0002 - Empório Boa Vista', v_cli_emp, 'VENDAS', v_vnd_id, CURRENT_DATE - 34, CURRENT_DATE - 4, 4882.00, 4882.00, 'LIQUIDADO', 'BOLETO', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '34 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '4 days', 4882.00, 'BOLETO', 'Conta Corrente Principal', 'Boleto compensado', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '4 days');

    INSERT INTO vendas (numero_venda, cliente_id, canal_venda, data_venda, status, forma_pagamento, prazo_pagamento_dias, desconto_valor, valor_subtotal, valor_total, custo_total_mercadoria, observacoes, criado_por, criado_em)
    VALUES ('VND-2026-0003', v_cli_prosa, 'B2B_ATACADO', NOW() - INTERVAL '14 days', 'FATURADA', 'PIX', 15, 0.00, 2887.00, 2887.00, 1126.00, 'Pedido especial Café & Prosa Caruaru', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '14 days')
    RETURNING id INTO v_vnd_id;
    INSERT INTO vendas_itens (venda_id, produto_id, quantidade, preco_unitario, custo_unitario_momento, subtotal) VALUES
        (v_vnd_id, v_p_bourb_pa, 30.000, 34.90, 14.2000, 1047.00),
        (v_vnd_id, v_p_micr_pa, 40.000, 46.00, 17.5000, 1840.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, observacao, criado_por, criado_em) VALUES
        (v_p_bourb_pa, v_loc_pa, 'SAIDA_VENDA', 'SAIDA', 30.000, 14.2000, 126.000, 96.000, 'VENDAS', v_vnd_id, 'Faturamento VND-2026-0003', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '14 days'),
        (v_p_micr_pa, v_loc_pa, 'SAIDA_VENDA', 'SAIDA', 40.000, 17.5000, 58.000, 18.000, 'VENDAS', v_vnd_id, 'Faturamento VND-2026-0003', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '14 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, cliente_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('RECEBER', v_cat_rec_b2b, 'Venda VND-2026-0003 - Café & Prosa Caruaru', v_cli_prosa, 'VENDAS', v_vnd_id, CURRENT_DATE - 14, CURRENT_DATE + 1, 2887.00, 1500.00, 'PARCIAL', 'PIX', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '14 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '10 days', 1500.00, 'PIX', 'Conta Corrente Principal', 'Adiantamento 50%', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '10 days');

    INSERT INTO vendas (numero_venda, cliente_id, canal_venda, data_venda, status, forma_pagamento, prazo_pagamento_dias, desconto_valor, valor_subtotal, valor_total, custo_total_mercadoria, observacoes, criado_por, criado_em)
    VALUES ('VND-2026-0004', v_cli_mari, 'ASSINATURA', NOW() - INTERVAL '3 days', 'FATURADA', 'CARTAO_CREDITO', 0, 0.00, 323.60, 323.60, 126.80, 'Kit Assinatura Mensal Premium', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '3 days')
    RETURNING id INTO v_vnd_id;
    INSERT INTO vendas_itens (venda_id, produto_id, quantidade, preco_unitario, custo_unitario_momento, subtotal) VALUES
        (v_vnd_id, v_p_bourb_pa, 4.000, 34.90, 14.2034, 139.60),
        (v_vnd_id, v_p_micr_pa, 4.000, 46.00, 17.5000, 184.00);
    INSERT INTO movimentacoes_estoque (produto_id, localizacao_id, tipo_movimentacao, direcao, quantidade, custo_unitario, saldo_anterior, saldo_posterior, origem_modulo, origem_id, observacao, criado_por, criado_em) VALUES
        (v_p_bourb_pa, v_loc_pa, 'SAIDA_VENDA', 'SAIDA', 4.000, 14.2034, 96.000, 92.000, 'VENDAS', v_vnd_id, 'Faturamento VND-2026-0004', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '3 days'),
        (v_p_micr_pa, v_loc_pa, 'SAIDA_VENDA', 'SAIDA', 4.000, 17.5000, 18.000, 14.000, 'VENDAS', v_vnd_id, 'Faturamento VND-2026-0004', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '3 days');
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, cliente_id, origem_modulo, origem_id, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('RECEBER', v_cat_rec_var, 'Venda VND-2026-0004 - Mariana Albuquerque', v_cli_mari, 'VENDAS', v_vnd_id, CURRENT_DATE - 3, CURRENT_DATE - 3, 323.60, 323.60, 'LIQUIDADO', 'CARTAO_CREDITO', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '3 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '3 days', 323.60, 'CARTAO_CREDITO', 'Conta Corrente Principal', 'Liquidação imediata assinatura', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '3 days');

    -- Despesa fixa administrativa (para compor fluxo de caixa realista)
    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, origem_modulo, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('PAGAR', v_cat_des_adm, 'Aluguel e Energia Galpão Torrefação (Mês Anterior)', 'MANUAL', CURRENT_DATE - 30, CURRENT_DATE - 20, 2450.00, 2450.00, 'LIQUIDADO', 'BOLETO', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '30 days')
    RETURNING id INTO v_fin_id;
    INSERT INTO liquidacoes_financeiras (lancamento_id, data_liquidacao, valor_liquidado, forma_pagamento, conta_bancaria, observacao, criado_por, criado_em)
    VALUES (v_fin_id, NOW() - INTERVAL '20 days', 2450.00, 'BOLETO', 'Conta Corrente Principal', 'Aluguel + energia', 'sistema@agrestegrao.com.br', NOW() - INTERVAL '20 days');

    INSERT INTO lancamentos_financeiros (tipo, categoria_financeira_id, descricao, origem_modulo, data_competencia, data_vencimento, valor_original, valor_pago, status, forma_pagamento, criado_por, criado_em)
    VALUES ('PAGAR', v_cat_des_adm, 'Aluguel e Energia Galpão Torrefação (Mês Atual)', 'MANUAL', CURRENT_DATE, CURRENT_DATE + 10, 2520.00, 0.00, 'PENDENTE', 'BOLETO', 'sistema@agrestegrao.com.br', NOW());
END $$;
