-- AGRESTE GRÃO ERP - Torrefação & Distribuidora de Café Artesanal
-- Migration 001: Estrutura Relacional Completa (PostgreSQL / Supabase)
-- Disciplina: Sistemas de Informação e Tecnologias (UFAPE - 2026.2)

-- 1. AUTENTICAÇÃO E AUDITORIA
CREATE TABLE IF NOT EXISTS usuarios (
    id              BIGSERIAL PRIMARY KEY,
    email           VARCHAR(255) NOT NULL UNIQUE,
    nome            VARCHAR(200) NOT NULL,
    perfil          VARCHAR(30)  NOT NULL DEFAULT 'GESTOR'
                    CHECK (perfil IN ('ADMIN', 'GESTOR', 'OPERADOR', 'FINANCEIRO')),
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    ultimo_acesso   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS auditoria_acessos (
    id              BIGSERIAL PRIMARY KEY,
    usuario_id      BIGINT       REFERENCES usuarios(id) ON DELETE RESTRICT,
    usuario_email   VARCHAR(255) NOT NULL,
    evento          VARCHAR(30)  NOT NULL
                    CHECK (evento IN ('LOGIN', 'LOGOUT', 'OPERACAO')),
    modulo          VARCHAR(50)  NOT NULL,
    detalhes        TEXT,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- 2. MÓDULO DE CADASTROS (ENTIDADES CENTRAIS)
CREATE TABLE IF NOT EXISTS categorias_produto (
    id              BIGSERIAL PRIMARY KEY,
    nome            VARCHAR(120) NOT NULL UNIQUE,
    tipo_padrao     VARCHAR(25)  NOT NULL
                    CHECK (tipo_padrao IN ('INSUMO', 'PRODUTO_ACABADO')),
    descricao       TEXT,
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS localizacoes_estoque (
    id              BIGSERIAL PRIMARY KEY,
    codigo          VARCHAR(30)  NOT NULL UNIQUE,
    nome            VARCHAR(120) NOT NULL,
    descricao       TEXT,
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS produtos (
    id                  BIGSERIAL PRIMARY KEY,
    sku                 VARCHAR(40)    NOT NULL UNIQUE,
    nome                VARCHAR(180)   NOT NULL,
    tipo                VARCHAR(25)    NOT NULL
                        CHECK (tipo IN ('INSUMO', 'PRODUTO_ACABADO')),
    categoria_id        BIGINT         NOT NULL REFERENCES categorias_produto(id) ON DELETE RESTRICT,
    localizacao_id      BIGINT         NOT NULL REFERENCES localizacoes_estoque(id) ON DELETE RESTRICT,
    unidade_medida      VARCHAR(15)    NOT NULL
                        CHECK (unidade_medida IN ('kg', 'un', 'pct', 'cx')),
    peso_unitario_kg    NUMERIC(10,4)  NOT NULL DEFAULT 1.0000 CHECK (peso_unitario_kg > 0),
    custo_medio         NUMERIC(12,4)  NOT NULL DEFAULT 0.0000 CHECK (custo_medio >= 0),
    preco_venda         NUMERIC(12,2)  NOT NULL DEFAULT 0.00   CHECK (preco_venda >= 0),
    estoque_atual       NUMERIC(12,3)  NOT NULL DEFAULT 0.000  CHECK (estoque_atual >= 0),
    estoque_minimo      NUMERIC(12,3)  NOT NULL DEFAULT 0.000  CHECK (estoque_minimo >= 0),
    ativo               BOOLEAN        NOT NULL DEFAULT TRUE,
    criado_por          VARCHAR(255)   NOT NULL DEFAULT 'sistema@agrestegrao.com.br',
    criado_em           TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    atualizado_em       TIMESTAMPTZ    NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fornecedores (
    id                  BIGSERIAL PRIMARY KEY,
    razao_social        VARCHAR(180) NOT NULL,
    nome_fantasia       VARCHAR(180) NOT NULL,
    documento           VARCHAR(30)  NOT NULL UNIQUE,
    email               VARCHAR(200),
    telefone            VARCHAR(40),
    cidade              VARCHAR(100) NOT NULL,
    estado              CHAR(2)      NOT NULL,
    prazo_entrega_dias  INTEGER      NOT NULL DEFAULT 5 CHECK (prazo_entrega_dias >= 0),
    ativo               BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_por          VARCHAR(255) NOT NULL DEFAULT 'sistema@agrestegrao.com.br',
    criado_em           TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS clientes (
    id                  BIGSERIAL PRIMARY KEY,
    nome                VARCHAR(180)  NOT NULL,
    segmento            VARCHAR(30)   NOT NULL
                        CHECK (segmento IN ('B2B_CAFETERIA', 'B2B_MERCADO', 'B2B_RESTAURANTE', 'B2C_VAREJO')),
    documento           VARCHAR(30)   NOT NULL UNIQUE,
    email               VARCHAR(200),
    telefone            VARCHAR(40),
    cidade              VARCHAR(100)  NOT NULL,
    estado              CHAR(2)       NOT NULL,
    limite_credito      NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (limite_credito >= 0),
    ativo               BOOLEAN       NOT NULL DEFAULT TRUE,
    criado_por          VARCHAR(255)  NOT NULL DEFAULT 'sistema@agrestegrao.com.br',
    criado_em           TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    atualizado_em       TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS categorias_financeiras (
    id              BIGSERIAL PRIMARY KEY,
    nome            VARCHAR(120) NOT NULL UNIQUE,
    tipo            VARCHAR(15)  NOT NULL CHECK (tipo IN ('RECEITA', 'DESPESA')),
    descricao       TEXT,
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- 3. MÓDULO DE COMPRAS
CREATE TABLE IF NOT EXISTS compras (
    id                      BIGSERIAL PRIMARY KEY,
    numero_pedido           VARCHAR(40)   NOT NULL UNIQUE,
    fornecedor_id           BIGINT        NOT NULL REFERENCES fornecedores(id) ON DELETE RESTRICT,
    data_pedido             DATE          NOT NULL DEFAULT CURRENT_DATE,
    data_previsao_entrega   DATE,
    data_recebimento        TIMESTAMPTZ,
    status                  VARCHAR(25)   NOT NULL DEFAULT 'RASCUNHO'
                            CHECK (status IN ('RASCUNHO', 'PEDIDO_ENVIADO', 'RECEBIDA', 'CANCELADA')),
    forma_pagamento         VARCHAR(40)   NOT NULL DEFAULT 'BOLETO',
    prazo_pagamento_dias    INTEGER       NOT NULL DEFAULT 30 CHECK (prazo_pagamento_dias >= 0),
    valor_frete             NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_frete >= 0),
    valor_total             NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    observacoes             TEXT,
    criado_por              VARCHAR(255)  NOT NULL,
    criado_em               TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    atualizado_em           TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS compras_itens (
    id              BIGSERIAL PRIMARY KEY,
    compra_id       BIGINT        NOT NULL REFERENCES compras(id) ON DELETE RESTRICT,
    produto_id      BIGINT        NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    quantidade      NUMERIC(12,3) NOT NULL CHECK (quantidade > 0),
    custo_unitario  NUMERIC(12,4) NOT NULL CHECK (custo_unitario >= 0),
    subtotal        NUMERIC(12,2) NOT NULL CHECK (subtotal >= 0)
);

-- 4. MÓDULO DE ESTOQUE (MOVIMENTAÇÕES IMUTÁVEIS)
CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
    id                  BIGSERIAL PRIMARY KEY,
    produto_id          BIGINT        NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    localizacao_id      BIGINT        NOT NULL REFERENCES localizacoes_estoque(id) ON DELETE RESTRICT,
    tipo_movimentacao   VARCHAR(30)   NOT NULL
                        CHECK (tipo_movimentacao IN (
                            'ENTRADA_COMPRA',
                            'SAIDA_PRODUCAO',
                            'ENTRADA_PRODUCAO',
                            'SAIDA_VENDA',
                            'AJUSTE_ENTRADA',
                            'AJUSTE_SAIDA',
                            'ESTORNO_CANCELAMENTO'
                        )),
    direcao             VARCHAR(10)   NOT NULL CHECK (direcao IN ('ENTRADA', 'SAIDA')),
    quantidade          NUMERIC(12,3) NOT NULL CHECK (quantidade > 0),
    custo_unitario      NUMERIC(12,4) NOT NULL DEFAULT 0.0000 CHECK (custo_unitario >= 0),
    saldo_anterior      NUMERIC(12,3) NOT NULL CHECK (saldo_anterior >= 0),
    saldo_posterior     NUMERIC(12,3) NOT NULL CHECK (saldo_posterior >= 0),
    origem_modulo       VARCHAR(25)   NOT NULL
                        CHECK (origem_modulo IN ('COMPRAS', 'OPERACIONAL', 'VENDAS', 'ESTOQUE')),
    origem_id           BIGINT,
    lote                VARCHAR(50),
    observacao          TEXT,
    criado_por          VARCHAR(255)  NOT NULL,
    criado_em           TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- 5. MÓDULO OPERACIONAL (ORDENS DE PRODUÇÃO / TORRA)
CREATE TABLE IF NOT EXISTS ordens_producao (
    id                      BIGSERIAL PRIMARY KEY,
    codigo_lote             VARCHAR(40)   NOT NULL UNIQUE,
    produto_acabado_id      BIGINT        NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    perfil_torra            VARCHAR(25)   NOT NULL
                            CHECK (perfil_torra IN ('CLARA', 'MEDIA', 'MEDIA_ESCURA', 'ESCURA')),
    moagem                  VARCHAR(25)   NOT NULL
                            CHECK (moagem IN ('GRAOS', 'MOIDO_COADO', 'MOIDO_ESPRESSO')),
    quantidade_planejada    NUMERIC(12,3) NOT NULL CHECK (quantidade_planejada > 0),
    quantidade_produzida    NUMERIC(12,3) NOT NULL DEFAULT 0.000 CHECK (quantidade_produzida >= 0),
    peso_grao_verde_kg      NUMERIC(12,3) NOT NULL DEFAULT 0.000 CHECK (peso_grao_verde_kg >= 0),
    peso_torrado_kg         NUMERIC(12,3) NOT NULL DEFAULT 0.000 CHECK (peso_torrado_kg >= 0),
    perda_torra_percentual  NUMERIC(6,2)  NOT NULL DEFAULT 0.00  CHECK (perda_torra_percentual >= 0 AND perda_torra_percentual <= 100),
    custo_insumos           NUMERIC(12,2) NOT NULL DEFAULT 0.00  CHECK (custo_insumos >= 0),
    custo_operacional       NUMERIC(12,2) NOT NULL DEFAULT 0.00  CHECK (custo_operacional >= 0),
    custo_unitario_final    NUMERIC(12,4) NOT NULL DEFAULT 0.0000 CHECK (custo_unitario_final >= 0),
    status                  VARCHAR(25)   NOT NULL DEFAULT 'PLANEJADA'
                            CHECK (status IN ('PLANEJADA', 'EM_PRODUCAO', 'CONCLUIDA', 'CANCELADA')),
    data_inicio             TIMESTAMPTZ,
    data_conclusao          TIMESTAMPTZ,
    observacoes             TEXT,
    criado_por              VARCHAR(255)  NOT NULL,
    criado_em               TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    atualizado_em           TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ordens_producao_insumos (
    id                      BIGSERIAL PRIMARY KEY,
    ordem_producao_id       BIGINT        NOT NULL REFERENCES ordens_producao(id) ON DELETE RESTRICT,
    insumo_id               BIGINT        NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    quantidade_planejada    NUMERIC(12,3) NOT NULL CHECK (quantidade_planejada > 0),
    quantidade_consumida    NUMERIC(12,3) NOT NULL DEFAULT 0.000 CHECK (quantidade_consumida >= 0),
    custo_unitario_momento  NUMERIC(12,4) NOT NULL DEFAULT 0.0000 CHECK (custo_unitario_momento >= 0),
    subtotal_custo          NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (subtotal_custo >= 0)
);

-- 6. MÓDULO DE VENDAS
CREATE TABLE IF NOT EXISTS vendas (
    id                      BIGSERIAL PRIMARY KEY,
    numero_venda            VARCHAR(40)   NOT NULL UNIQUE,
    cliente_id              BIGINT        NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    canal_venda             VARCHAR(25)   NOT NULL
                            CHECK (canal_venda IN ('B2B_ATACADO', 'LOJA_FISICA', 'ECOMMERCE', 'ASSINATURA')),
    data_venda              TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    status                  VARCHAR(25)   NOT NULL DEFAULT 'ORCAMENTO'
                            CHECK (status IN ('ORCAMENTO', 'CONFIRMADA', 'FATURADA', 'CANCELADA')),
    forma_pagamento         VARCHAR(40)   NOT NULL DEFAULT 'PIX',
    prazo_pagamento_dias    INTEGER       NOT NULL DEFAULT 0 CHECK (prazo_pagamento_dias >= 0),
    desconto_valor          NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (desconto_valor >= 0),
    valor_subtotal          NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_subtotal >= 0),
    valor_total             NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    custo_total_mercadoria  NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (custo_total_mercadoria >= 0),
    observacoes             TEXT,
    criado_por              VARCHAR(255)  NOT NULL,
    criado_em               TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    atualizado_em           TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS vendas_itens (
    id                      BIGSERIAL PRIMARY KEY,
    venda_id                BIGINT        NOT NULL REFERENCES vendas(id) ON DELETE RESTRICT,
    produto_id              BIGINT        NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    quantidade              NUMERIC(12,3) NOT NULL CHECK (quantidade > 0),
    preco_unitario          NUMERIC(12,2) NOT NULL CHECK (preco_unitario >= 0),
    custo_unitario_momento  NUMERIC(12,4) NOT NULL DEFAULT 0.0000 CHECK (custo_unitario_momento >= 0),
    subtotal                NUMERIC(12,2) NOT NULL CHECK (subtotal >= 0)
);

-- 7. MÓDULO FINANCEIRO
CREATE TABLE IF NOT EXISTS lancamentos_financeiros (
    id                      BIGSERIAL PRIMARY KEY,
    tipo                    VARCHAR(15)   NOT NULL CHECK (tipo IN ('PAGAR', 'RECEBER')),
    categoria_financeira_id BIGINT        NOT NULL REFERENCES categorias_financeiras(id) ON DELETE RESTRICT,
    descricao               VARCHAR(255)  NOT NULL,
    fornecedor_id           BIGINT        REFERENCES fornecedores(id) ON DELETE RESTRICT,
    cliente_id              BIGINT        REFERENCES clientes(id) ON DELETE RESTRICT,
    origem_modulo           VARCHAR(25)   NOT NULL DEFAULT 'MANUAL'
                            CHECK (origem_modulo IN ('COMPRAS', 'VENDAS', 'OPERACIONAL', 'MANUAL')),
    origem_id               BIGINT,
    data_competencia        DATE          NOT NULL DEFAULT CURRENT_DATE,
    data_vencimento         DATE          NOT NULL,
    valor_original          NUMERIC(12,2) NOT NULL CHECK (valor_original > 0),
    valor_pago              NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_pago >= 0),
    status                  VARCHAR(20)   NOT NULL DEFAULT 'PENDENTE'
                            CHECK (status IN ('PENDENTE', 'PARCIAL', 'LIQUIDADO', 'CANCELADO')),
    forma_pagamento         VARCHAR(40)   NOT NULL DEFAULT 'PIX',
    observacoes             TEXT,
    criado_por              VARCHAR(255)  NOT NULL,
    criado_em               TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    atualizado_em           TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_valor_pago_limite CHECK (valor_pago <= valor_original)
);

CREATE TABLE IF NOT EXISTS liquidacoes_financeiras (
    id                  BIGSERIAL PRIMARY KEY,
    lancamento_id       BIGINT        NOT NULL REFERENCES lancamentos_financeiros(id) ON DELETE RESTRICT,
    data_liquidacao     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    valor_liquidado     NUMERIC(12,2) NOT NULL CHECK (valor_liquidado > 0),
    forma_pagamento     VARCHAR(40)   NOT NULL,
    conta_bancaria      VARCHAR(80)   NOT NULL DEFAULT 'Conta Corrente Principal',
    observacao          TEXT,
    criado_por          VARCHAR(255)  NOT NULL,
    criado_em           TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- 8. ÍNDICES PARA PERFORMANCE OPERACIONAL E ANÁLISES TEMPORAIS (2ª VA)
CREATE INDEX IF NOT EXISTS idx_produtos_tipo ON produtos(tipo);
CREATE INDEX IF NOT EXISTS idx_produtos_categoria ON produtos(categoria_id);
CREATE INDEX IF NOT EXISTS idx_compras_fornecedor_data ON compras(fornecedor_id, data_pedido);
CREATE INDEX IF NOT EXISTS idx_compras_status ON compras(status);
CREATE INDEX IF NOT EXISTS idx_mov_estoque_produto_data ON movimentacoes_estoque(produto_id, criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_mov_estoque_origem ON movimentacoes_estoque(origem_modulo, origem_id);
CREATE INDEX IF NOT EXISTS idx_op_status_data ON ordens_producao(status, criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_vendas_cliente_data ON vendas(cliente_id, data_venda DESC);
CREATE INDEX IF NOT EXISTS idx_vendas_status_canal ON vendas(status, canal_venda);
CREATE INDEX IF NOT EXISTS idx_fin_tipo_status_venc ON lancamentos_financeiros(tipo, status, data_vencimento);
CREATE INDEX IF NOT EXISTS idx_fin_origem ON lancamentos_financeiros(origem_modulo, origem_id);
CREATE INDEX IF NOT EXISTS idx_liq_data ON liquidacoes_financeiras(data_liquidacao DESC);
CREATE INDEX IF NOT EXISTS idx_auditoria_data ON auditoria_acessos(criado_em DESC);

-- 9. VIEWS GERENCIAIS E OPERACIONAIS (BASE PARA OPERAÇÃO E 2ª VA)
CREATE OR REPLACE VIEW vw_posicao_estoque AS
SELECT
    p.id,
    p.sku,
    p.nome,
    p.tipo,
    c.nome AS categoria,
    l.codigo AS localizacao_codigo,
    l.nome AS localizacao_nome,
    p.unidade_medida,
    p.estoque_atual,
    p.estoque_minimo,
    p.custo_medio,
    p.preco_venda,
    ROUND(p.estoque_atual * p.custo_medio, 2) AS valor_estoque,
    CASE
        WHEN p.estoque_atual <= 0 THEN 'SEM_ESTOQUE'
        WHEN p.estoque_atual <= p.estoque_minimo THEN 'CRITICO'
        WHEN p.estoque_atual <= p.estoque_minimo * 1.25 THEN 'ATENCAO'
        ELSE 'NORMAL'
    END AS status_estoque,
    p.ativo
FROM produtos p
JOIN categorias_produto c ON c.id = p.categoria_id
JOIN localizacoes_estoque l ON l.id = p.localizacao_id;

CREATE OR REPLACE VIEW vw_fluxo_caixa_realizado AS
SELECT
    liq.id AS liquidacao_id,
    liq.data_liquidacao,
    lf.id AS lancamento_id,
    lf.tipo,
    CASE WHEN lf.tipo = 'RECEBER' THEN 'ENTRADA' ELSE 'SAIDA' END AS direcao,
    cf.nome AS categoria_financeira,
    lf.origem_modulo,
    lf.origem_id,
    lf.descricao,
    liq.forma_pagamento,
    liq.conta_bancaria,
    liq.valor_liquidado,
    CASE WHEN lf.tipo = 'RECEBER' THEN liq.valor_liquidado ELSE -liq.valor_liquidado END AS impacto_caixa,
    liq.criado_por
FROM liquidacoes_financeiras liq
JOIN lancamentos_financeiros lf ON lf.id = liq.lancamento_id
JOIN categorias_financeiras cf ON cf.id = lf.categoria_financeira_id
WHERE lf.status <> 'CANCELADO';
