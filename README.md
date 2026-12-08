# ☕ Agreste Grão ERP — Torrefação & Distribuidora de Café Artesanal

Sistema Integrado de Gestão Empresarial (ERP simplificado) desenvolvido para a **1ª VA** da disciplina **Sistemas de Informação e Tecnologias** (Bacharelado em Ciência da Computação — UFAPE, 2026.2).

## Visão Geral e Módulos Integrados

O sistema modela as operações centrais de uma torrefação e distribuidora de café artesanal localizada em Garanhuns/PE, integrando 7 módulos sobre banco relacional **PostgreSQL (Supabase)** com autenticação obrigatória via **Google OAuth (OIDC)**:

- **Autenticação & Auditoria (`src/auth/google_auth.py`)**: login obrigatório com conta Google (`st.login("google")`), sincronização na tabela `usuarios` e trilha de auditoria (`auditoria_acessos`).
- **Cadastros (`src/services/cadastros_service.py`)**: CRUD completo de Produtos (Insumos e Produtos Acabados), Categorias, Localizações de Estoque, Fornecedores, Clientes e Plano de Contas Financeiro.
- **Compras (`src/services/compras_service.py`)**: pedidos multi-item; ao confirmar o recebimento, dá entrada automática no Estoque (com rateio de frete e recálculo de custo médio ponderado) e cria o título em Contas a Pagar.
- **Estoque (`src/services/estoque_service.py`)**: posição atual, alertas de estoque crítico/mínimo, extrato imutável (`movimentacoes_estoque`) e ajustes de inventário com justificativa obrigatória.
- **Operacional / Torra (`src/services/operacional_service.py`)**: ordens de produção com consumo automático de insumos no início do lote, cálculo de perda de torra (%) e custo unitário real na conclusão, entrada do produto acabado no Estoque e lançamento de custo operacional no Financeiro.
- **Vendas (`src/services/vendas_service.py`)**: orçamentos, pedidos e faturamento com validação de limite de crédito e disponibilidade de estoque, baixa automática gravando o CMV, geração de Contas a Receber, emissão de comprovante e estorno não-destrutivo.
- **Financeiro (`src/services/financeiro_service.py`)**: Contas a Pagar, Contas a Receber, detecção de atrasos, liquidações parciais/totais, lançamentos manuais e Fluxo de Caixa realizado com saldo acumulado.

## Arquitetura e Estrutura do Projeto

```text
agreste-grao-erp/
├── app.py                              # Ponto de entrada Streamlit e navegação dos módulos
├── requirements.txt                    # Dependências Python para execução e Streamlit Cloud
├── .streamlit/
│   ├── config.toml                     # Tema visual e configurações do cliente Streamlit
│   └── secrets.toml.example            # Modelo de segredos (sem credenciais reais)
├── sql/
│   ├── 001_schema.sql                  # DDL PostgreSQL (15 tabelas, constraints, índices, views)
│   └── 002_seed_demo.sql               # Carga inicial coerente (cadastros + histórico)
├── src/
│   ├── config.py                       # Carregamento seguro de segredos e env vars
│   ├── auth/google_auth.py             # Autenticação Google OIDC e auditoria
│   ├── database/                       # Conexão SQLAlchemy/PostgreSQL e migrations
│   ├── services/                       # Regras de negócio e transações integradas ACID
│   └── ui/                             # Interface web Streamlit modularizada
├── tests/                              # Testes automatizados de integração e smoke da UI
└── docs/
    ├── DOCUMENTACAO_TECNICA_1VA.md     # Documentação técnica completa (Markdown)
    ├── DOCUMENTACAO_TECNICA_1VA.docx   # Documentação técnica formatada (Word + diagramas)
    └── GUIA_DEPLOY_SUPABASE_CLOUD.md   # Guia passo a passo de deploy na nuvem
```

## Execução Local

### 1. Instalar dependências
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configurar credenciais (Supabase + Google OAuth)
1. Execute `sql/001_schema.sql` e `sql/002_seed_demo.sql` no **SQL Editor** do seu projeto no Supabase.
2. Copie `.streamlit/secrets.toml.example` para `.streamlit/secrets.toml` e preencha sua URL do PostgreSQL (Session Pooler) e as credenciais OAuth 2.0 do Google (`client_id`, `client_secret`, `cookie_secret`, `redirect_uri = "http://localhost:8501/oauth2callback"`).
   > **Atenção:** nunca versione ou inclua `.streamlit/secrets.toml` ou `.env` no Git ou no arquivo ZIP de entrega.

### 3. Executar a aplicação
```bash
streamlit run app.py
```

### 4. Executar testes automatizados (opcional)
```bash
pip install pytest
pytest -v
```
> Os testes automatizados usam um banco SQLite temporário isolado e validam todas as regras de negócio, integrações entre módulos e renderização das 8 telas do Streamlit sem precisar de credenciais externas.

## Publicação no Streamlit Community Cloud

Consulte o passo a passo completo em [`docs/GUIA_DEPLOY_SUPABASE_CLOUD.md`](docs/GUIA_DEPLOY_SUPABASE_CLOUD.md).
