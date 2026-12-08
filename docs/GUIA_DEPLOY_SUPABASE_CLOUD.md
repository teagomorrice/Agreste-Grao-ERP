# Guia Passo a Passo de Publicação
## Supabase (PostgreSQL) + Google OAuth + GitHub + Streamlit Community Cloud

Este guia detalha o passo a passo completo para publicar o **Agreste Grão ERP** na nuvem com **zero credenciais expostas no código-fonte**.

---

## Etapa 1 — Configurar o Banco de Dados PostgreSQL no Supabase

1. Acesse [https://supabase.com](https://supabase.com) e crie uma conta ou faça login.
2. Clique em **New Project**, defina:
   - **Name**: `agreste-grao-erp`
   - **Database Password**: crie uma senha forte e **anote-a** (sem caracteres especiais que quebrem URL, ou faça URL-encode).
   - **Region**: `South America (São Paulo)` (`sa-east-1`).
3. Aguarde o provisionamento do projeto.
4. No menu lateral do Supabase, clique em **SQL Editor** ➔ **New query**:
   - Abra o arquivo `sql/001_schema.sql`, copie todo o conteúdo, cole no SQL Editor e clique em **Run**. Confirme `Success`.
   - Abra uma nova query, copie todo o conteúdo de `sql/002_seed_demo.sql`, cole e clique em **Run**. Confirme `Success` (isso cria os cadastros iniciais e histórico coerente para demonstração e 2ª VA).
5. Agora obtenha a string de conexão compatível com o Streamlit Community Cloud:
   - Clique em **Connect** (no topo do painel do Supabase) ➔ aba **Connection String** ➔ **Transaction pooler** ou **Session pooler** (⚠️ **IMPORTANTE**: use o **Session Pooler** na porta `5432` — ex.: `aws-0-sa-east-1.pooler.supabase.com:5432`, pois o Streamlit Community Cloud utiliza IPv4 e a conexão direta do Supabase é IPv6).
   - Substitua `[YOUR-PASSWORD]` pela senha do passo 2 e adicione `?sslmode=require` ao final:
     ```
     postgresql+psycopg2://postgres.<PROJECT_REF>:<SUA_SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require
     ```

---

## Etapa 2 — Configurar Autenticação com Conta Google (Google Cloud Console)

1. Acesse [https://console.cloud.google.com](https://console.cloud.google.com).
2. Crie um novo projeto (ex.: `Agreste Grao ERP`) ou selecione um existente.
3. No menu lateral, vá em **APIs e Serviços** ➔ **Tela de permissão OAuth** (Google Auth Platform / Branding & Audience):
   - Tipo de usuário: **Externo** (para permitir login de qualquer conta Google ou institucional `@ufape.edu.br`).
   - Preencha Nome do app (`Agreste Grão ERP`), E-mail de suporte e E-mail do desenvolvedor.
   - Em **Público-alvo / Audience**, clique em **Publicar aplicativo** (ou mantenha em teste e adicione o e-mail do professor e o seu em *Usuários de teste* — recomenda-se publicar para não bloquear a avaliação!).
4. Vá em **Clientes / Credenciais** ➔ **Criar credenciais** ➔ **ID do cliente OAuth**:
   - Tipo de aplicativo: **Aplicativo da Web**.
   - Nome: `Streamlit Agreste Grao ERP`.
   - Em **URIs de redirecionamento autorizados**, adicione:
     - `http://localhost:8501/oauth2callback` (para testes locais)
     - `https://SEU-APP-AQUI.streamlit.app/oauth2callback` (você pode ajustar o subdomínio exato após publicar no Streamlit Cloud na Etapa 4!)
5. Clique em **Criar** e guarde o **Client ID** e o **Client Secret**.

---

## Etapa 3 — Publicar o Código-Fonte no GitHub (Sem Credenciais!)

1. Crie um repositório no GitHub (ex.: `agreste-grao-erp`).
2. Verifique que **não existe** nenhum arquivo `.env` ou `.streamlit/secrets.toml` rastreado pelo Git (o `.gitignore` já bloqueia ambos).
3. No terminal, na pasta do projeto:
   ```powershell
   git init
   git add .
   git commit -m "feat: implementa Agreste Grao ERP completo para 1a VA"
   git branch -M main
   git remote add origin https://github.com/SEU-USUARIO/agreste-grao-erp.git
   git push -u origin main
   ```

---

## Etapa 4 — Publicar no Streamlit Community Cloud

1. Acesse [https://share.streamlit.io](https://share.streamlit.io) e entre com sua conta GitHub.
2. Clique em **Create app** ➔ **Yup, I have an app** (Deploy from existing repo).
3. Selecione:
   - **Repository**: `SEU-USUARIO/agreste-grao-erp`
   - **Branch**: `main`
   - **Main file path**: `app.py`
   - **App URL (custom subdomain)**: escolha um nome limpo, ex.: `agreste-grao-erp.streamlit.app`
4. Antes de clicar em Deploy, clique em **Advanced settings**:
   - Escolha **Python 3.12** ou **Python 3.13**.
   - Em **Secrets**, cole e preencha com os valores reais das Etapas 1 e 2:
     ```toml
     [database]
     url = "postgresql+psycopg2://postgres.<PROJECT_REF>:<SUA_SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require"

     [auth]
     redirect_uri = "https://agreste-grao-erp.streamlit.app/oauth2callback"
     cookie_secret = "COLE_AQUI_UMA_STRING_ALEATORIA_DE_64_CARACTERES"

     [auth.google]
     client_id = "SEU_CLIENT_ID.apps.googleusercontent.com"
     client_secret = "SEU_CLIENT_SECRET"
     server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
     ```
     > Para gerar `cookie_secret`, rode no terminal: `python -c "import secrets; print(secrets.token_hex(32))"`
5. Clique em **Deploy!**
6. Confirme no Google Cloud Console (Etapa 2, passo 4) que a URI de redirecionamento autorizada corresponde exatamente à URL final do app (`https://SEU-SUBDOMINIO.streamlit.app/oauth2callback`).

---

## Etapa 5 — Checklist Final Antes de Enviar o Link no Classroom

- [ ] Acessar a URL pública em janela anônima do navegador.
- [ ] Clicar em **Entrar com conta Google** e confirmar login com sucesso.
- [ ] Testar a navegação em todos os 8 módulos na barra lateral.
- [ ] Executar um fluxo integrado completo (ex.: receber compra ➔ conferir Estoque e Contas a Pagar ➔ faturar venda ➔ liquidar no Financeiro).
- [ ] Recarregar a página (`F5`) e confirmar que todos os dados permaneceram persistidos no Supabase.
- [ ] Conferir que o arquivo `.zip` enviado no Classroom **não contém** `.streamlit/secrets.toml`, `.env` ou qualquer senha/token.
