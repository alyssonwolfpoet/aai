# AAI - API FastAPI com Autenticação, IA e RAG

API RESTful construída com **FastAPI**, **SQLAlchemy** e **PostgreSQL/SQLite**, com autenticação JWT, gerenciamento de usuários, controle de acesso por roles (ADMIN/USER), **RAG com pgvector**, chat com histórico, e integração multi-provedor de IA (Ollama + NVIDIA NIM) com ferramentas (busca web, YouTube, PDF/Excel, calculadora).

---

## 📋 Funcionalidades

| Módulo | Recursos |
|--------|----------|
| **Autenticação** | Cadastro, login, geração de token JWT (Bearer), refresh tokens |
| **Usuários** | Perfil próprio, atualização de dados, exclusão de conta |
| **Administração** | Listar todos os usuários, atualizar/desativar qualquer usuário (apenas ADMIN) |
| **Documentos/RAG** | Upload (PDF, TXT, CSV, DOCX, ODT), indexação vetorial automática, consulta semântica |
| **Chat** | Conversas com histórico persistido, RAG opcional por documento, resposta estruturada (texto, LaTeX, código) |
| **IA / LLM** | Multi-provedor (Ollama / NVIDIA NIM), agente com ferramentas, transcrição YouTube, busca web, geração PDF/Excel, calculadora |

---

## 🗂️ Estrutura do Projeto

```
aai/
├── main.py                 # Ponto de entrada da aplicação FastAPI
├── requirements.txt        # Dependências Python
├── Dockerfile              # Imagem Docker da aplicação
├── docker-compose.yml      # Orquestração com Docker Compose (PostgreSQL + pgvector)
├── docker-compose2.yml     # Arquivo alternativo de Docker Compose
├── .env                    # Variáveis de ambiente
├── app.db                  # Banco de dados SQLite (fallback/dev)
│
├── api/
│   └── v1/
│       ├── auth.py         # Rotas de autenticação (register, login)
│       ├── users.py        # Rotas de usuário autenticado (/me)
│       ├── admin.py        # Rotas administrativas (apenas ADMIN)
│       ├── llm.py          # Rota simples de IA (compatibilidade)
│       ├── documents.py    # Upload, listagem, RAG query de documentos
│       └── chat.py         # Conversas, mensagens, chat com RAG
│
├── core/
│   ├── database.py         # Configuração SQLAlchemy + sessão do banco (SQLite/PostgreSQL)
│   ├── deps.py             # Dependências de autenticação (JWT, roles, usuário atual)
│   ├── security.py         # Hash de senha (bcrypt) e criação/validação de tokens JWT
│   ├── ia.py               # Agente LangChain v1 com ferramentas + histórico do banco
│   ├── llm_providers.py    # Fábrica de LLMs (Ollama ChatOllama / NVIDIA ChatNVIDIA)
│   ├── rag.py              # Pipeline RAG: loaders, chunking, embeddings, pgvector
│   ├── document_loader.py  # Seleção de loader por extensão (PDF, TXT, CSV, DOCX, ODT)
│   ├── tools.py            # Ferramentas: web_search, load_web_page, generate_pdf, generate_excel, calculator, current_datetime
│   └── vectorstore.py      # (se existir) Utilitários de vector store
│
├── models/
│   ├── user.py             # Modelo SQLAlchemy de Usuário
│   ├── document.py         # Modelo SQLAlchemy de Documento
│   └── chat.py             # Modelos Conversation e Message
│
├── repositories/
│   ├── user_repository.py  # CRUD de usuários
│   ├── document_repository.py  # CRUD de documentos
│   └── chat_repository.py  # CRUD de conversas e mensagens
│
├── schemas/
│   ├── user.py             # Schemas Pydantic de usuário/auth
│   ├── document.py         # Schemas de documento e RAG
│   └── chat.py             # Schemas de conversa, mensagem, chat request/response
│
└── uploads/                # Diretório de arquivos enviados (organizado por user_id)
```

---

## 🚀 Como Executar

### Pré-requisitos

- Python 3.11+
- [Ollama](https://ollama.com) instalado e rodando (para provedor Ollama)
- **PostgreSQL com pgvector** (recomendado para RAG) - Supabase usa PostgreSQL com extensão pgvector para busca semântica e RAG
- SQLite (fallback)
- Docker e Docker Compose (opcional, para containerização)

### 1. Clonar o repositório

```bash
git clone <url-do-repositorio>
cd aai
```

### 2. Criar ambiente virtual e instalar dependências

```bash
# Criar ambiente virtual
python -m venv .venv

# Ativar (Windows PowerShell)
.venv\Scripts\Activate.ps1

# Instalar dependências
pip install -r requirements.txt
```

### 3. Configurar variáveis de ambiente

Copie o arquivo `.env` existente ou crie um novo:

```env
# App
SECRET_KEY="sua-chave-secreta-super-segura"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Database (SQLite para dev, PostgreSQL para produção/RAG)
DATABASE_URL="sqlite:///./app.db"
# DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/aai"

# LLM Provider: "ollama" | "nvidia"
LLM_PROVIDER="ollama"

# Ollama
OLLAMA_BASE_URL="http://localhost:11434"
OLLAMA_MODEL="gemma4:e2b"
OLLAMA_TEMPERATURE="0.7"
EMBEDDING_MODEL="nomic-embed-text"

# NVIDIA NIM (se usar LLM_PROVIDER=nvidia)
NVIDIA_API_KEY="sua-chave-nvidia"
NVIDIA_MODEL="nvidia/nemotron-3.5-super-vl-120b-a12b"
NVIDIA_BASE_URL="https://integrate.api.nvidia.com/v1"
NVIDIA_TEMPERATURE="0.7"
NVIDIA_EMBEDDING_MODEL="nvidia/embed-qa-4"
```

### 4. Rodar a aplicação localmente

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

A API estará disponível em: `http://localhost:8000`

Documentação interativa (Swagger): `http://localhost:8000/docs`

---

## 🐳 Executando com Docker (Recomendado para RAG)

O `docker-compose.yml` sobe PostgreSQL com pgvector + a API:

```bash
docker-compose up --build
```

A aplicação ficará disponível na porta `8000` com PostgreSQL na porta `5432`.

### Usando apenas o Dockerfile

```bash
docker build -t aai-api .
docker run -p 8000:8000 --env-file .env aai-api
```

---

## 📚 Endpoints da API

### Autenticação (`/api/v1/auth`)

| Método | Endpoint | Descrição | Acesso |
|--------|----------|-----------|--------|
| POST | `/register` | Cadastra um novo usuário | Público |
| POST | `/register-form` | Cadastro via form OAuth2 | Público |
| POST | `/login` | Login e retorna token JWT | Público |
| POST | `/login-token` | Login com schema Pydantic | Público |

### Usuários (`/api/v1/users`)

| Método | Endpoint | Descrição | Acesso |
|--------|----------|-----------|--------|
| GET | `/me` | Retorna dados do usuário logado | Autenticado |
| PATCH | `/me` | Atualiza email/senha do próprio usuário | Autenticado |
| DELETE | `/me` | Deleta a própria conta | Autenticado |

### Administração (`/api/v1/admin`)

| Método | Endpoint | Descrição | Acesso |
|--------|----------|-----------|--------|
| GET | `/users` | Lista todos os usuários | Apenas ADMIN |
| PATCH | `/users/{user_id}` | Atualiza qualquer usuário | Apenas ADMIN |
| DELETE | `/users/{user_id}` | Deleta qualquer usuário | Apenas ADMIN |

### Documentos / RAG (`/api/v1/documents`)

| Método | Endpoint | Descrição | Acesso |
|--------|----------|-----------|--------|
| POST | `/upload` | **Upload de arquivo** (PDF, TXT, CSV, DOCX, ODT) + indexação automática em background | Autenticado |
| GET | `/` | Lista todos os documentos do usuário | Autenticado |
| GET | `/{document_id}` | Obtém detalhes de um documento | Autenticado |
| DELETE | `/{document_id}` | Deleta documento (arquivo + banco + vetores) | Autenticado |
| POST | `/{document_id}/reprocess` | Reindexa documento (se falhou ou atualizou) | Autenticado |
| POST | `/rag/query` | **Consulta RAG** - busca semântica + resposta do LLM | Autenticado |

### Chat (`/api/v1/chat`)

| Método | Endpoint | Descrição | Acesso |
|--------|----------|-----------|--------|
| POST | `/conversations` | Cria nova conversa | Autenticado |
| GET | `/conversations` | Lista conversas do usuário | Autenticado |
| GET | `/conversations/{id}` | Obtém conversa com mensagens | Autenticado |
| GET | `/conversations/{id}/messages` | Lista mensagens de uma conversa | Autenticado |
| PATCH | `/conversations/{id}` | Atualiza título da conversa | Autenticado |
| DELETE | `/conversations/{id}` | Deleta conversa | Autenticado |
| POST | `/send` | **Envia mensagem** (com RAG opcional, resposta estruturada) | Autenticado |
| POST | `/send-simple` | Envia mensagem simples (sem agente, apenas LLM) | Autenticado |

### IA / LLM Simples (`/api/v1/llm`)

| Método | Endpoint | Descrição | Acesso |
|--------|----------|-----------|--------|
| POST | `/llm` | Envia prompt para o assistente de IA (compatibilidade) | Público |

---

## 🔐 Modelos de Dados

### Usuário

```json
{
  "id": 1,
  "email": "usuario@exemplo.com",
  "role": "USER",
  "is_active": true
}
```

**Roles:** `USER` (padrão) e `ADMIN`.

### Documento

```json
{
  "id": 1,
  "filename": "abc123_documento.pdf",
  "original_filename": "documento.pdf",
  "content_type": "application/pdf",
  "file_size": 102400,
  "upload_date": "2024-01-15T10:30:00Z",
  "is_processed": true
}
```

### Conversa

```json
{
  "id": 1,
  "user_id": 1,
  "title": "Minha conversa",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:35:00Z"
}
```

---

## 🤖 Integração com IA (Multi-provedor + Ferramentas)

### Provedores Suportados

| Provedor | Modelos | Configuração |
|----------|---------|--------------|
| **Ollama** (padrão) | `gemma4:e2b`, `llama3`, `mistral`, etc. | `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |
| **NVIDIA NIM** | `nemotron-3.5-super-vl-120b-a12b`, `nemotron-3-ultra`, etc. | `NVIDIA_API_KEY`, `NVIDIA_MODEL` |

Defina `LLM_PROVIDER=ollama` ou `LLM_PROVIDER=nvidia` no `.env`.

### Agente com Ferramentas (`core/ia.py`)

O agente usa **LangChain v1** (`create_agent` + `AgentExecutor`) com:

| Ferramenta | Descrição |
|------------|-----------|
| `youtube` | Transcrição de vídeos do YouTube (apenas ID: `21G-hvykfVo`) |
| `web_search` | Busca na internet via DuckDuckGo |
| `load_web_page` | Extrai conteúdo de uma URL |
| `generate_pdf` | Gera PDF a partir de texto |
| `generate_excel` | Gera Excel a partir de JSON (lista de listas ou dicts) |
| `calculator` | Calcula expressões matemáticas (via `simpleeval`) |
| `current_datetime` | Retorna data/hora atual |

### Memória de Conversa

- **Persistida no banco** (tabela `messages`) por conversa
- Recuperada automaticamente via `session_id` (`user_{id}_conv_{conv_id}`)
- Suporta tanto o agente (com ferramentas) quanto chain simples

### Resposta Estruturada (`agentCall_structured`)

Retorna:
```json
{
  "response": "texto completo",
  "blocks": [
    {"type": "text", "content": "..."},
    {"type": "latex", "content": "E = mc^2"},
    {"type": "code", "content": "print('hello')", "language": "python"}
  ],
  "sources": [{"type": "web", "url": "https://..."}]
}
```

---

## 🔍 RAG (Retrieval-Augmented Generation)

### Pipeline

1. **Upload** → Salva em `uploads/{user_id}/` + registro no banco
2. **Background Task** → `load_and_split()` (chunking 1000/200) → `OllamaEmbeddings` (nomic-embed-text) → `PGVectorStore.add_documents()`
3. **Query** → `similarity_search_with_score()` filtrado por `user_id` (+ `document_id` opcional) → Constrói contexto → `llmcall()` → Resposta + fontes

### Requisitos

- **PostgreSQL com extensão `pgvector`** (não funciona com SQLite)
- `DATABASE_URL` apontando para PostgreSQL
- Tabela `document_chunks` criada automaticamente no startup (`init_vectorstore_table`)

### Exemplo de Uso RAG

```bash
# 1. Upload documento
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer SEU_TOKEN" \
  -F "file=@documento.pdf"

# 2. Consultar RAG direto
curl -X POST http://localhost:8000/api/v1/documents/rag/query \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question": "O que diz o documento sobre X?", "document_id": 1}'

# 3. Chat com RAG (usa histórico da conversa + documentos)
curl -X POST http://localhost:8000/api/v1/chat/send \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Resuma o documento", "use_rag": true, "document_id": 1}'
```

---

## 💬 Exemplos de Requisição

### Chat com IA (simples)

```bash
curl -X POST http://localhost:8000/api/v1/llm/llm \
  -H "Content-Type: application/json" \
  -d '"Qual é a capital do Brasil?"'
```

**Resposta:**
```json
{ "response": "A capital do Brasil é Brasília." }
```

### Transcrição de vídeo do YouTube

```bash
curl -X POST http://localhost:8000/api/v1/llm/llm \
  -H "Content-Type: application/json" \
  -d '"21G-hvykfVo"'
```

> ✅ Envie apenas o **ID do vídeo** (não a URL completa)

### Chat com Conversa + RAG

```bash
# Criar conversa
curl -X POST http://localhost:8000/api/v1/chat/conversations \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Estudo de documento"}'

# Enviar mensagem com RAG
curl -X POST http://localhost:8000/api/v1/chat/send \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Explique o conceito principal", "conversation_id": 1, "use_rag": true, "document_id": 5}'
```

### Geração de PDF/Excel via Agente

O agente pode gerar arquivos quando solicitado:
- "Gere um PDF com um resumo deste tópico"
- "Crie uma planilha Excel com os dados: [['Nome', 'Idade'], ['Ana', 20], ['João', 22]]"

---

## 🛠️ Scripts Adicionais

| Arquivo | Descrição |
|---------|-----------|
| `docker-clean-total.ps1` | Limpeza completa de containers/imagens Docker (PowerShell) |
| `docker-compose2.yml` | Arquivo alternativo de Docker Compose |
| `exportar_projeto_com_arvore.ps1` | Exporta a estrutura do projeto (PowerShell) |
| `ARQUITETURA_BANCO_DUAL.md` | Documentação da arquitetura dual SQLite/PostgreSQL |
| `PENSAMENTOS_ARQUITETURA.md` | Notas de arquitetura e decisões técnicas |

---

## 📦 Tecnologias Utilizadas

### Core
- [FastAPI](https://fastapi.tiangolo.com/) - Framework web assíncrono
- [SQLAlchemy](https://www.sqlalchemy.org/) - ORM (async + sync)
- [PostgreSQL](https://www.postgresql.org/) + [pgvector](https://github.com/pgvector/pgvector) - Banco vetorial
- [SQLite](https://www.sqlite.org/) - Fallback para desenvolvimento
- [Passlib](https://passlib.readthedocs.io/) + bcrypt - Hash de senhas
- [Python-JOSE](https://github.com/jpadilla/pyjose) - JWT
- [Pydantic](https://docs.pydantic.dev/) - Validação de dados
- [Alembic](https://alembic.sqlalchemy.org/) - Migrations (configurado em requirements)

### IA / LLM
- [LangChain](https://langchain.com/) v1 - Orquestração de agentes
- [LangChain Ollama](https://python.langchain.com/docs/integrations/chat/ollama) - ChatOllama, OllamaEmbeddings
- [LangChain NVIDIA](https://python.langchain.com/docs/integrations/chat/nvidia_ai_endpoints) - ChatNVIDIA, NVIDIAEmbeddings
- [LangChain Postgres](https://python.langchain.com/docs/integrations/vectorstores/pgvector) - PGVectorStore
- [YouTube Transcript API](https://github.com/jdepoix/youtube-transcript-api) - Legendas do YouTube

### Document Loaders
- [PyPDF](https://pypdf.readthedocs.io/) - PDF
- [python-docx](https://python-docx.readthedocs.io/) - DOCX
- [unstructured](https://unstructured.io/) - ODT, outros formatos

### Ferramentas
- [DuckDuckGo Search](https://github.com/langchain-ai/langchain/tree/master/libs/community/langchain_community/tools/duckduckgo_search) - Busca web
- [WebBaseLoader](https://python.langchain.com/docs/integrations/document_loaders/web_base) - Carregamento de páginas
- [ReportLab](https://www.reportlab.com/) - Geração de PDF
- [OpenPyXL](https://openpyxl.readthedocs.io/) - Geração de Excel
- [simpleeval](https://simpleeval.readthedocs.io/) - Calculadora segura
- [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/) + [lxml](https://lxml.de/) - Parsing HTML

### Infraestrutura
- [Docker](https://www.docker.com/) + [Docker Compose](https://docs.docker.com/compose/) - Containerização
- [Uvicorn](https://www.uvicorn.org/) - ASGI server
- [python-dotenv](https://github.com/theskumar/python-dotenv) - Variáveis de ambiente
- [python-multipart](https://github.com/andrew-d/python-multipart) - Upload de arquivos

---

## 📄 Licença

Este projeto está sob a licença MIT. Sinta-se à vontade para usar, modificar e distribuir.

---

## 👨‍💻 Autor

Desenvolvido com ❤️ usando FastAPI, Python, PostgreSQL/pgvector e LangChain.

![Diagrama do Modelo de Dados do Supabase](supabase-schema-spkrtptmpckadciwmlpc.png)