# AAI - API FastAPI com Autenticação e IA

API RESTful construída com **FastAPI**, **SQLAlchemy** e **SQLite**, com autenticação JWT, gerenciamento de usuários, controle de acesso por roles (ADMIN/USER) e integração com IA (Ollama + LangChain) para transcrição de vídeos do YouTube.

---

## 📋 Funcionalidades

| Módulo | Recursos |
|--------|----------|
| **Autenticação** | Cadastro, login, geração de token JWT (Bearer) |
| **Usuários** | Perfil próprio, atualização de dados, exclusão de conta |
| **Administração** | Listar todos os usuários, atualizar/desativar qualquer usuário (apenas ADMIN) |
| **IA / LLM** | Chat com assistente em português, transcrição de vídeos do YouTube via LangChain + Ollama |

---

## 🗂️ Estrutura do Projeto

```
aai/
├── main.py                 # Ponto de entrada da aplicação FastAPI
├── requirements.txt        # Dependências Python
├── Dockerfile              # Imagem Docker da aplicação
├── docker-compose.yml      # Orquestração com Docker Compose
├── .env                    # Variáveis de ambiente
├── app.db                  # Banco de dados SQLite (gerado automaticamente)
│
├── api/
│   └── v1/
│       ├── auth.py         # Rotas de autenticação (register, login)
│       ├── users.py        # Rotas de usuário autenticado (/me)
│       ├── admin.py        # Rotas administrativas (apenas ADMIN)
│       └── llm.py          # Rota de IA com transcrição do YouTube
│
├── core/
│   ├── database.py         # Configuração SQLAlchemy + sessão do banco
│   ├── deps.py             # Dependências de autenticação (JWT, roles)
│   ├── security.py         # Hash de senha (bcrypt) e criação de tokens JWT
│   └── ia.py               # Integração com Ollama, LangChain e YouTube Transcript
│
├── models/
│   └── user.py             # Modelo SQLAlchemy de Usuário
│
├── repositories/
│   └── user_repository.py  # Camada de acesso a dados (CRUD de usuários)
│
└── schemas/
    └── user.py             # Schemas Pydantic (validação de entrada/saída)
```

---

## 🚀 Como Executar

### Pré-requisitos

- Python 3.11+
- [Ollama](https://ollama.com) instalado e rodando (para a funcionalidade de IA)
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

Copie o arquivo `.env` existente ou crie um novo com as variáveis necessárias:

```env
SECRET_KEY="sua-chave-secreta-aqui"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=60
DATABASE_URL="sqlite:///./app.db"
OLLAMA_KEY="sua-chave-ollama"
```

### 4. Rodar a aplicação localmente

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

A API estará disponível em: `http://localhost:8000`

Documentação interativa (Swagger): `http://localhost:8000/docs`

---

## 🐳 Executando com Docker

### Usando Docker Compose

```bash
docker-compose up --build
```

A aplicação ficará disponível na porta `8000`.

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

### IA / LLM (`/api/v1/llm`)

| Método | Endpoint | Descrição | Acesso |
|--------|----------|-----------|--------|
| POST | `/llm` | Envia prompt para o assistente de IA | Público |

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

**Roles disponíveis:** `USER` (padrão) e `ADMIN`.

---

## 🤖 Integração com IA (Ollama + LangChain)

O módulo `core/ia.py` utiliza:

- **ChatOllama** com o modelo `gemma4:e2b`
- **YouTubeTranscriptApi** para extrair legendas de vídeos do YouTube
- **LangChain** para criação de agente com ferramentas

Exemplo de uso: (`create_tool_calling_agent` + `AgentExecutor`) para criação de agente com ferramentas
- **Memória de conversa** em memória (`history`) que mantém o contexto entre requisições

### Ferramenta `youtube`
� Exemplos de Requisição

### Chat com IA

```bash
curl -X POST http://localhost:8000/api/v1/llm/llm \
  -H "Content-Type: application/json" \
  -d '"Qual é a capital do Brasil?"'
```

Resposta:

```json
{
  "response": "A capital do Brasil é Brasília."
}
```

### Transcrição de vídeo do YouTube

```bash
curl -X POST http://localhost:8000/api/v1/llm/llm \
  -H "Content-Type: application/json" \
  -d '"21G-hvykfVo"'
```

---

## �
Envie apenas o **ID do vídeo** (não a URL completa):

- ✅ Correto: `21G-hvykfVo`
- ❌ Errado: `https://youtu.be/21G-hvykfVo`

### Memória de conversa

O agente mantém um histórico em memória (`history` lista) que acumula mensagens do usuário (`HumanMessage`) e respostas do assistente (`AIMessage`) após cada chamada. Isso permite que o modelo tenha contexto de conversas anteriores dentro da mesma sessão do processo.

### Funções disponíveis em `core/ia.py`

| Função | Descrição |
|--------|-----------|
| `agentCall(user_input)` | Usa o agente com ferramentas (incluindo transcrição do YouTube) e mantém histórico |
| `llmcall(user_input)` | Usa uma chain simples (sem ferramentas) com histórico, ideal para chat geral |

Exemplo de uso: envie o ID de um vídeo do YouTube para obter a transcrição, ou faça perguntas gerais em português

## 🛠️ Scripts Adicionais

| Arquivo | Descrição |
|---------|-----------|
| `docker-clean-total.ps1` | Limpeza completa de containers/imagens Docker (PowerShell) |
| `docker-compose2.yml` | Arquivo alternativo de Docker Compose |
| `exportar_projeto_com_arvore.ps1` | Exporta a estrutura do projeto (PowerShell) |

---

## 📦 Tecnologias Utilizadas

- [FastAPI](https://fastapi.tiangolo.com/) - Framework web
- [SQLAlchemy](https://www.sqlalchemy.org/) - ORM
- [SQLite](https://www.sqlite.org/) - Banco de dados
- [Passlib](https://passlib.readthedocs.io/) + bcrypt - Hash de senhas
- [Python-JOSE](https://github.com/jpadilla/pyjose) - JWT
- [LangChain](https://langchain.com/) + [LangChain Ollama](https://python.langchain.com/docs/integrations/chat/ollama) - IA
- [YouTube Transcript API](https://github.com/jdepoix/youtube-transcript-api) - Transcrição de vídeos
- [Pydantic](https://docs.pydantic.dev/) - Validação de dados
- [Docker](https://www.docker.com/) - Containerização

---

## 📄 Licença

Este projeto está sob a licença MIT. Sinta-se à vontade para usar, modificar e distribuir.

---

## 👨‍💻 Autor

Desenvolvido com ❤️ usando FastAPI e Python.