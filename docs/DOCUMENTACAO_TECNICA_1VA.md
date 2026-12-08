# Documentação Técnica — 1ª VA
## Agreste Grão ERP — Sistema Integrado de Gestão para Torrefação & Distribuidora de Café Artesanal

**Instituição:** Universidade Federal do Agreste de Pernambuco (UFAPE)  
**Curso:** Bacharelado em Ciência da Computação  
**Disciplina:** Sistemas de Informação e Tecnologias (Período 2026.2)  
**Docente:** Prof. Dr. Assuero Fonseca Ximenes  
**Etapa:** 1ª Verificação de Aprendizagem (1ª VA) — Desenvolvimento do ERP e Documentação Técnica  

---

## 1. Descrição do Sistema

### 1.1 Contextualização Organizacional
A **Agreste Grão — Torrefação & Distribuidora de Café Artesanal** representa uma empresa real de pequeno a médio porte localizada em Garanhuns/PE (Agreste Meridional de Pernambuco). Sua operação envolve a compra de café verde especial (grão cru) de produtores regionais e cooperativas mineiras, bem como embalagens valvuladas e rótulos; a transformação industrial artesanal em lotes de torra e moagem; o controle rigoroso de estoques por localização; a distribuição comercial multicanal (cafeterias B2B, empórios, restaurantes, loja física, e-commerce e clube de assinatura); e a gestão financeira completa de contas a pagar, contas a receber e fluxo de caixa.

Sem um Sistema Integrado de Gestão (ERP), esse tipo de operação sofre com desconexão entre setores: compras feitas sem visibilidade do estoque mínimo, ausência de rastreamento da perda de peso durante a torra (tipicamente entre 15% e 22%), cálculo impreciso do custo unitário real de cada lote, vendas faturadas sem verificação de saldo ou limite de crédito e dificuldade em consolidar o fluxo de caixa.

### 1.2 Objetivo do Sistema
Desenvolver um **ERP simplificado, integrado e publicado em nuvem**, capaz de registrar, validar, integrar e persistir de forma consistente as operações transacionais centrais da empresa, produzindo uma base de dados relacional estruturada, temporal e auditável que servirá diretamente à camada de **Business Intelligence (2ª VA)**.

### 1.3 Escopo das Funcionalidades Implementadas (1ª VA)
- **Autenticação obrigatória via conta Google (OIDC)** com registro de usuários e trilha de auditoria.
- **CRUD completo** das entidades cadastrais (Produtos/Insumos, Categorias, Localizações de Estoque, Fornecedores, Clientes e Plano de Contas Financeiro).
- **Gestão de Compras** com múltiplos itens, rateio proporcional de frete, entrada automática em Estoque (com recálculo de custo médio ponderado) e geração automática de Contas a Pagar.
- **Gestão de Estoque** com separação entre insumos e produtos acabados, controle por localização, alertas de reposição, histórico imutável de movimentações e ajustes de inventário justificados.
- **Gestão Operacional (Ordens de Produção / Torra)** com consumo automático de insumos no início do lote, cálculo de perda de torra (%) e custo unitário real na conclusão, entrada automática do produto acabado e lançamento do custo operacional no Financeiro.
- **Gestão de Vendas** (Orçamentos, Pedidos e Faturamento) com validação de limite de crédito e disponibilidade em estoque, baixa automática com captura do CMV (Custo da Mercadoria Vendida), geração automática de Contas a Receber, emissão/download de comprovante e estorno não-destrutivo.
- **Gestão Financeira** consolidando Contas a Pagar, Contas a Receber, detecção automática de títulos atrasados, liquidações parciais ou totais, lançamentos manuais e extrato de Fluxo de Caixa realizado com saldo acumulado.

---

## 2. Descrição dos Módulos do Sistema

| Módulo | Papel no Sistema | Principais Funcionalidades | Integrações Obrigatórias |
| :--- | :--- | :--- | :--- |
| **Autenticação & Controle de Acesso** | Identificar usuários via conta Google e garantir rastreabilidade das operações | Login Google OIDC, sincronização em `usuarios`, perfis de acesso, log em `auditoria_acessos` | Integrado a todos os módulos (cada operação persiste `criado_por` e timestamp) |
| **Cadastros** | Base mestra das entidades organizacionais | CRUD de Produtos (Insumos e Acabados), Categorias, Localizações, Fornecedores, Clientes e Plano de Contas | Alimenta Compras, Estoque, Operacional, Vendas e Financeiro |
| **Compras** | Gerir aquisições de matérias-primas e embalagens | Criação de pedidos multi-item, previsão de entrega, recebimento e cancelamento | Atualiza **Estoque** (`ENTRADA_COMPRA` + custo médio) e gera `PAGAR` no **Financeiro** |
| **Estoque** | Controlar saldos, custos e movimentações físicas | Posição atual, alertas críticos, extrato imutável (`movimentacoes_estoque`), ajuste manual | Recebe movimentos de **Compras**, **Operacional** e **Vendas** |
| **Operacional (Torra)** | Executar a atividade-fim da empresa (produção de lotes de café torrado) | Planejamento com insumos (BOM), início de torra, conclusão com cálculo de perda % e custo unitário, cancelamento | Consome insumos e entra produtos acabados no **Estoque**; lança custo operacional no **Financeiro** |
| **Vendas** | Controlar o processo comercial e geração de receitas | Orçamentos, pedidos, faturamento, comprovante exportável, histórico e estorno | Valida crédito no **Financeiro**, baixa **Estoque** (`SAIDA_VENDA`), gera `RECEBER` no **Financeiro** |
| **Financeiro** | Consolidar os impactos monetários e o caixa da empresa | Contas a Pagar, Contas a Receber, liquidações parciais/totais, lançamentos manuais e Fluxo de Caixa | Recebe títulos automáticos de **Compras**, **Operacional** e **Vendas** |

---

## 3. Modelo de Dados (MER)

O banco de dados foi modelado em **PostgreSQL** (hospedado no **Supabase**) na Terceira Forma Normal (3FN), utilizando **15 tabelas transacionais/cadastrais** e **2 views operacionais** (`vw_posicao_estoque` e `vw_fluxo_caixa_realizado`). Todas as chaves estrangeiras utilizam `ON DELETE RESTRICT` para impedir a perda acidental de integridade histórica.

![Diagrama MER - Agreste Grão ERP](diagrams/mer_diagram.png)

### 3.1 Diagrama MER (Mermaid)
```mermaid
erDiagram
    USUARIOS ||--o{ AUDITORIA_ACESSOS : registra
    CATEGORIAS_PRODUTO ||--o{ PRODUTOS : classifica
    LOCALIZACOES_ESTOQUE ||--o{ PRODUTOS : armazena
    PRODUTOS ||--o{ MOVIMENTACOES_ESTOQUE : sofre
    LOCALIZACOES_ESTOQUE ||--o{ MOVIMENTACOES_ESTOQUE : localiza

    FORNECEDORES ||--o{ COMPRAS : fornece
    COMPRAS ||--|{ COMPRAS_ITENS : contem
    PRODUTOS ||--o{ COMPRAS_ITENS : adquirido_em

    PRODUTOS ||--o{ ORDENS_PRODUCAO : gera_acabado
    ORDENS_PRODUCAO ||--|{ ORDENS_PRODUCAO_INSUMOS : consome
    PRODUTOS ||--o{ ORDENS_PRODUCAO_INSUMOS : utilizado_como_insumo

    CLIENTES ||--o{ VENDAS : realiza
    VENDAS ||--|{ VENDAS_ITENS : contem
    PRODUTOS ||--o{ VENDAS_ITENS : vendido_em

    CATEGORIAS_FINANCEIRAS ||--o{ LANCAMENTOS_FINANCEIROS : categoriza
    FORNECEDORES ||--o{ LANCAMENTOS_FINANCEIROS : credor_em
    CLIENTES ||--o{ LANCAMENTOS_FINANCEIROS : devedor_em
    LANCAMENTOS_FINANCEIROS ||--o{ LIQUIDACOES_FINANCEIRAS : liquidado_por
```

### 3.2 Dicionário das Principais Entidades
1. **`usuarios` e `auditoria_acessos`**: armazenam os usuários autenticados via Google (`email` único, `perfil`, `ultimo_acesso`) e os eventos de acesso/operação com `TIMESTAMPTZ`.
2. **`categorias_produto` e `localizacoes_estoque`**: classificam itens (`INSUMO` vs `PRODUTO_ACABADO`) e definem depósitos físicos (`DEP-GV`, `DEP-EMB`, `AREA-TORRA`, `DEP-PA`).
3. **`produtos`**: entidade unificada com `sku` único, `tipo`, `unidade_medida`, `custo_medio` (`NUMERIC(12,4)`), `preco_venda`, `estoque_atual` (`CHECK >= 0`) e `estoque_minimo`.
4. **`fornecedores` e `clientes`**: parceiros comerciais com `documento` (CPF/CNPJ único), localização (`cidade`/`estado`), `prazo_entrega_dias` (fornecedores) e `segmento`/`limite_credito` (clientes).
5. **`compras` e `compras_itens`**: cabeçalho e itens dos pedidos de compra, incluindo frete, condição de pagamento e timestamps (`data_pedido`, `data_recebimento`).
6. **`movimentacoes_estoque`**: livro-razão **imutável** de todas as entradas e saídas (`saldo_anterior`, `saldo_posterior`, `custo_unitario`, `origem_modulo`, `origem_id`, `lote`, `criado_por`, `criado_em`).
7. **`ordens_producao` e `ordens_producao_insumos`**: controlam os lotes de torra (`codigo_lote` único, `perfil_torra`, `moagem`, `peso_grao_verde_kg`, `peso_torrado_kg`, `perda_torra_percentual`, `custo_insumos`, `custo_operacional`, `custo_unitario_final`).
8. **`vendas` e `vendas_itens`**: registram orçamentos, pedidos e faturamentos por `canal_venda`, capturando `custo_unitario_momento` e `custo_total_mercadoria` (CMV) no momento exato do faturamento — dado crítico para análise de margem bruta na 2ª VA.
9. **`categorias_financeiras`, `lancamentos_financeiros` e `liquidacoes_financeiras`**: plano de contas, títulos a pagar/receber vinculados à origem (`origem_modulo`, `origem_id`) e histórico imutável de pagamentos/recebimentos que compõem o Fluxo de Caixa.

---

## 4. Integração entre Módulos e Fluxo de Dados

Todas as operações integradas são executadas dentro de **transações ACID** (`with get_connection() as conn:`): se qualquer validação falhar (ex.: saldo insuficiente em um dos itens), o banco executa *rollback* integral, impedindo estados parciais ou inconsistentes.

![Fluxo de Integração entre Módulos](diagrams/fluxo_integracao.png)

### 4.1 Operações Multi-Módulo Implementadas
1. **Recebimento de Compra (`Compras ➔ Estoque + Financeiro`)**:
   - Rateia proporcionalmente o valor do frete sobre os itens comprados para compor o custo unitário efetivo.
   - Chama o motor atômico de estoque (`ENTRADA_COMPRA`), atualizando `estoque_atual`, recalculando o **Custo Médio Ponderado** e gravando linha imutável em `movimentacoes_estoque`.
   - Cria automaticamente um título `PAGAR` em `lancamentos_financeiros` com vencimento calculado (`hoje + prazo_pagamento_dias`), referenciando `origem_modulo='COMPRAS'` e `origem_id=compra.id`.
2. **Ciclo da Ordem de Produção / Torra (`Operacional ➔ Estoque + Financeiro`)**:
   - **Início (`PLANEJADA ➔ EM_PRODUCAO`)**: valida estoque de todos os insumos (grão verde, embalagens, rótulos), efetua `SAIDA_PRODUCAO` no Estoque e congela o `custo_unitario_momento` em `ordens_producao_insumos`.
   - **Conclusão (`EM_PRODUCAO ➔ CONCLUIDA`)**: calcula a perda de torra (`(peso_verde - peso_torrado) / peso_verde * 100`) e o custo unitário final (`(custo_insumos + custo_operacional) / quantidade_produzida`), efetua `ENTRADA_PRODUCAO` do produto acabado no Estoque (recalculando custo médio) e, se houver custo operacional (`> 0`), gera título `PAGAR` no Financeiro.
   - **Cancelamento de OP em produção**: estorna automaticamente os insumos consumidos via `ESTORNO_CANCELAMENTO` no Estoque, sem apagar histórico.
3. **Faturamento e Estorno de Venda (`Vendas ➔ Estoque + Financeiro`)**:
   - **Faturamento (`ORCAMENTO/CONFIRMADA ➔ FATURADA`)**: verifica o limite de crédito do cliente (somando títulos a receber em aberto + valor da venda), valida estoque disponível, registra `SAIDA_VENDA` no Estoque, grava o CMV na venda e cria título `RECEBER` no Financeiro (com liquidação imediata opcional para vendas à vista).
   - **Cancelamento de venda faturada não liquidada**: reverte o estoque via `ESTORNO_CANCELAMENTO` e altera o status do título financeiro para `CANCELADO`, mantendo rastreabilidade integral.
4. **Liquidação de Títulos (`Financeiro ➔ Fluxo de Caixa`)**:
   - Suporta baixas parciais e totais. Cada baixa cria um registro imutável em `liquidacoes_financeiras` e atualiza `valor_pago` e `status` (`PARCIAL` ou `LIQUIDADO`), alimentando a view `vw_fluxo_caixa_realizado`.

---

## 5. Regras de Negócio

| Código | Regra de Negócio | Justificativa e Relação com o Contexto |
| :--- | :--- | :--- |
| **RN01** | **Proibição de Estoque Negativo** (`CHECK (estoque_atual >= 0)` + validação em serviço) | Impede faturar café ou iniciar torras sem lastro físico real em estoque. |
| **RN02** | **Separação Insumo vs. Produto Acabado** | Apenas `INSUMO` pode ser consumido em ordens de produção e apenas `PRODUTO_ACABADO` pode ser comercializado em vendas. |
| **RN03** | **Recálculo Automático de Custo Médio Ponderado** | A cada compra recebida (com rateio de frete) ou torra concluída, o custo médio é recalculado, refletindo a variação real do preço da saca de café. |
| **RN04** | **Validação de Perda de Torra** (`peso_torrado <= peso_grao_verde`) | Na torrefação de café há perda de umidade/massa (15%–22%); peso torrado maior que o verde indica erro de pesagem e é bloqueado. |
| **RN05** | **Validação de Limite de Crédito em Vendas a Prazo** | Para clientes B2B com prazo > 0, bloqueia novo faturamento a prazo caso `(títulos em aberto + nova venda) > limite_credito`, prevenindo inadimplência. |
| **RN06** | **Captura Histórica do CMV no Faturamento** | O custo médio do produto é congelado em `vendas_itens.custo_unitario_momento` no ato da venda, garantindo cálculo exato de margem bruta na 2ª VA mesmo quando custos futuros mudarem. |
| **RN07** | **Histórico Imutável e Proibição de Exclusão Destrutiva** | Movimentações de estoque, liquidações financeiras, compras, OPs e vendas nunca são apagadas; cancelamentos geram status `CANCELADA` e movimentos `ESTORNO_CANCELAMENTO`, e cadastros com histórico sofrem *soft delete* (`ativo = FALSE`). |
| **RN08** | **Bloqueio de Inativação com Saldo Positivo** | Produtos com `estoque_atual > 0` não podem ser inativados até que o saldo seja zerado formalmente. |
| **RN09** | **Justificativa Obrigatória em Ajustes de Inventário** | Ajustes manuais de estoque exigem observação mínima de 5 caracteres para controle de perdas e auditoria. |
| **RN10** | **Proteção de Títulos Integrados no Financeiro** | Títulos gerados por `COMPRAS`, `VENDAS` ou `OPERACIONAL` não podem ser cancelados manualmente no Financeiro — o estorno deve ocorrer na operação de origem para evitar descasamento entre módulos. |
| **RN11** | **Bloqueio de Liquidação Acima do Saldo em Aberto** | Garante `valor_pago <= valor_original` tanto na camada de aplicação quanto em constraint do PostgreSQL. |
| **RN12** | **Integridade de Caixa em Vendas Liquidadas** | Vendas que já possuem recebimento liquidado no caixa não podem ser canceladas diretamente, preservando a conciliação bancária. |
| **RN13** | **Desconto Limitado ao Subtotal** | Impede vendas com valor líquido zerado ou negativo por erro de digitação no desconto. |
| **RN14** | **Rastreabilidade por Usuário Google e Temporalidade** | Toda operação relevante grava `criado_por` (e-mail autenticado via Google) e timestamp `TIMESTAMPTZ`, atendendo requisitos de segurança e análises temporais da 2ª VA. |

---

## 6. Arquitetura do Sistema

O projeto adota uma **Arquitetura em Camadas (Layered Architecture)** organizada com separação clara de responsabilidades:

![Arquitetura do Sistema](diagrams/arquitetura_sistema.png)

1. **Camada de Apresentação (`app.py` e `src/ui/`)**: exclusivamente responsável pela renderização Streamlit, formulários, validação básica de entrada, formatação monetária BRL e exibição de feedbacks, sem conter SQL ou lógica de negócio acoplada.
2. **Camada de Autenticação (`src/auth/google_auth.py`)**: integra o protocolo **Google OpenID Connect (OIDC)** nativo do Streamlit (`st.login("google")` / `st.user` / `st.logout()`), realiza o provisionamento automático do usuário na tabela `usuarios` e registra eventos em `auditoria_acessos`.
3. **Camada de Serviços / Regras de Negócio (`src/services/`)**: concentra todas as regras de negócio (RN01–RN14), orquestração transacional entre módulos e exceções de domínio (`RegraNegocioError`). Permite testes automatizados independentes da interface gráfica.
4. **Camada de Persistência (`src/database/` e `sql/`)**: gerencia conexões via SQLAlchemy com *connection pooling* (`pool_pre_ping=True`, `pool_recycle=300`) voltado ao **PostgreSQL hospedado no Supabase**, além dos scripts versionados de DDL (`001_schema.sql`) e carga inicial (`002_seed_demo.sql`).

### 6.1 Preparação para a 2ª VA (Business Intelligence)
A modelagem já antecipa os indicadores gerenciais da 2ª VA sem necessidade de refatoração estrutural:
- **Comercial**: faturamento temporal, ticket médio, mix por canal (`canal_venda`) e segmento (`clientes.segmento`), margem bruta real (`valor_total - custo_total_mercadoria`).
- **Produção / Qualidade**: taxa média de perda de torra por perfil (`CLARA`, `MEDIA`, `ESCURA`), evolução do custo unitário de produção, volume torrado por período.
- **Suprimentos e Estoque**: giro de estoque, ruptura/criticidade (`vw_posicao_estoque`), evolução do custo de aquisição por fornecedor e lead time.
- **Financeiro**: fluxo de caixa realizado (`vw_fluxo_caixa_realizado`), inadimplência/títulos atrasados, distribuição de despesas por categoria financeira e saldo projetado.
