# Arquitetura Dual: Supabase (Produção) + SQLite (Desenvolvimento/Fallback)

> Documento de decisão arquitetural — **não implementar sem aprovação**

---

## 🎯 Objetivo

Usar **Supabase (PostgreSQL + pgvector)** como banco principal em produção, mantendo **SQLite (`app.db`)** como fallback local para desenvolvimento offline, testes e portabilidade.

---

## 📊 Matriz de Responsabilidades

| Camada | Produção (Supabase) | Desenvolvimento Local (SQLite) |
|--------|---------------------|--------------------------------|
| **Dados relacionais**<br>(users, documents, conversations, messages) | PostgreSQL (Supabase) | SQLite (`app.db`) — mesmo schema via SQLAlchemy |
| **Vetores / RAG** | `pgvector` (tabela `document_chunks`) | **ChromaDB** em `./chroma_db/` (arquivos locais) |
| **Arquivos uploadados** | Supabase Storage (S3-compatível) | Pasta `uploads/{user_id}/` |
| **Auth** | Supabase Auth (JWT, OAuth, MFA, RLS) | JWT local (atual) — *opcional migrar futuramente* |

---

## ⚙️ Configuração por Ambiente

### Variáveis de ambiente (`.env`)

```bash
# ============================
# PRODUÇÃO — Supabase
# ============================
DATABASE_URL=postgresql://postgres:senha@db.xxx.supabase.co:5432/postgres
VECTOR_STORE=pgvector
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_ROLE_KEY=eyJ...
SUPABASE_STORAGE_BUCKET=documents

# ============================
# DESENVOLVIMENTO — Local
# ============================
# DATABASE_URL=sqlite:///./app.db
# VECTOR_STORE=chroma
# CHROMA_PERSIST_DIR=./chroma_db
# UPLOAD_DIR=./uploads
```

> **Nota**: O `DATABASE_URL` único controla o banco relacional. O `VECTOR_STORE` controla onde os embeddings vivem.

---

## 🏗️ Abstração no Código

### `core/database.py` — Já pronto
```python
# SQLAlchemy usa DATABASE_URL — funciona para SQLite e PostgreSQL sem mudanças
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")
engine = create_engine(DATABASE_URL, echo=False)
```

### `core/rag.py` — Nova fábrica de Vector Store
```python
# core/rag.py (conceito)
from abc import ABC, abstractmethod
from typing import List, Dict, Any
from langchain_core.documents import Document as LCDocument

class VectorStore(ABC):
    @abstractmethod
    def add_documents(self, docs: List[LCDocument], user_id: int, document_id: int) -> None: ...
    @abstractmethod
    def similarity_search(self, query: str, user_id: int, document_id: int | None, top_k: int) -> List[Dict]: ...
    @abstractmethod
    def delete_document(self, document_id: int) -> None: ...

class ChromaVectorStore(VectorStore):
    """Implementação para desenvolvimento local (SQLite + ChromaDB)."""
    def __init__(self, persist_dir: str = "./chroma_db"):
        from langchain_chroma import Chroma
        from core.llm_providers import get_embeddings
        self.store = Chroma(
            persist_directory=persist_dir,
            embedding_function=get_embeddings(),
            collection_metadata={"hnsw:space": "cosine"}
        )

    def add_documents(self, docs, user_id, document_id):
        # Adiciona metadados de isolamento
        for d in docs:
            d.metadata.update({"user_id": user_id, "document_id": document_id})
        self.store.add_documents(docs)

    def similarity_search(self, query, user_id, document_id, top_k):
        filter_dict = {"user_id": user_id}
        if document_id:
            filter_dict["document_id"] = document_id
        results = self.store.similarity_search_with_score(query, k=top_k, filter=filter_dict)
        return [{"content": r[0].page_content, "metadata": r[0].metadata, "similarity": 1 - r[1]} for r in results]

    def delete_document(self, document_id):
        self.store.delete(where={"document_id": document_id})


class PgVectorStore(VectorStore):
    """Implementação para produção (Supabase/PostgreSQL + pgvector)."""
    def __init__(self, connection_string: str):
        from langchain_postgres import PGVector
        from core.llm_providers import get_embeddings
        self.store = PGVector(
            connection=connection_string,
            embeddings=get_embeddings(),
            collection_name="document_chunks",
            use_jsonb=True,
        )

    def add_documents(self, docs, user_id, document_id):
        for d in docs:
            d.metadata.update({"user_id": user_id, "document_id": document_id})
        self.store.add_documents(docs)

    def similarity_search(self, query, user_id, document_id, top_k):
        filter_dict = {"user_id": user_id}
        if document_id:
            filter_dict["document_id"] = document_id
        results = self.store.similarity_search_with_score(query, k=top_k, filter=filter_dict)
        return [{"content": r[0].page_content, "metadata": r[0].metadata, "similarity": 1 - r[1]} for r in results]

    def delete_document(self, document_id):
        self.store.delete(where={"document_id": document_id})


def get_vector_store() -> VectorStore:
    """Factory: seleciona implementação baseada em VECTOR_STORE."""
    store_type = os.getenv("VECTOR_STORE", "chroma").lower()
    if store_type == "pgvector":
        db_url = os.getenv("DATABASE_URL")
        if not db_url or not db_url.startswith("postgresql"):
            raise ValueError("VECTOR_STORE=pgvector requer DATABASE_URL postgresql")
        return PgVectorStore(db_url)
    return ChromaVectorStore(os.getenv("CHROMA_PERSIST_DIR", "./chroma_db"))
```

---

## 🐳 Docker Compose Atualizado (`docker-compose2.yml`)

```yaml
version: '3.8'

services:
  fastapi:
    build: .
    container_name: fastapi_leve
    restart: unless-stopped
    ports:
      - "8000:8000"
    volumes:
      - .:/app
    command: uvicorn main:app --host 0.0.0.0 --port 8000 --reload
    environment:
      - DATABASE_URL=postgresql://aai:aai@postgres:5432/aai
      - VECTOR_STORE=pgvector
    depends_on:
      - postgres
      - ollama

  postgres:
    image: pgvector/pgvector:pg16
    container_name: aai_postgres
    restart: unless-stopped
    environment:
      POSTGRES_DB: aai
      POSTGRES_USER: aai
      POSTGRES_PASSWORD: aai
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U aai -d aai"]
      interval: 5s
      timeout: 5s
      retries: 5

  ollama:
    image: ollama/ollama
    container_name: ollama
    restart: unless-stopped
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    entrypoint: ["/bin/sh", "-c", "ollama serve & sleep 5 && ollama pull gemma4:e2b && ollama pull nomic-embed-text && wait"]

  streamlit:
    build: ./steamlit
    command: streamlit run app/main.py --server.port 8501
    volumes:
      - ./:/usr/src/app
    ports:
      - 8501:8501
    depends_on:
      - fastapi

volumes:
  postgres_data:
  ollama_data:
```

> **Para desenvolvimento puramente local (sem Postgres)**: comente o serviço `postgres`, remova `depends_on`, e use `.env.local` com `DATABASE_URL=sqlite:///./app.db` e `VECTOR_STORE=chroma`.

---

## 📦 Requirements Atualizados

```txt
# ... existentes ...
langchain-chroma          # ChromaDB para desenvolvimento local
langchain-postgres        # PGVector para Supabase/PostgreSQL
psycopg2-binary           # Driver PostgreSQL (SQLAlchemy)
# pytesseract, pdf2image, PyMuPDF, pdfplumber, Pillow  # OCR (já estão)
```

---

## 🔄 Fluxo de Dados RAG (Unificado)

```mermaid
flowchart TD
    A[Upload Documento] --> B[Salvar metadados no SQLAlchemy<br/>(users, documents, conversations)]
    B --> C{VECTOR_STORE?}
    C -->|chroma| D[ChromaVectorStore.add_documents<br/>persist_dir=./chroma_db]
    C -->|pgvector| E[PgVectorStore.add_documents<br/>Supabase/PostgreSQL]
    D --> F[Query RAG]
    E --> F
    F --> G{VECTOR_STORE?}
    G -->|chroma| H[ChromaVectorStore.similarity_search<br/>filter user_id + document_id]
    G -->|pgvector| I[PgVectorStore.similarity_search<br/>filter user_id + document_id]
    H --> J[Contexto para LLM]
    I --> J
```

---

## 🛡️ Isolamento por Usuário (Obrigatório em Ambos)

```python
# Em ambas as implementações, TODO write/read filtra por user_id
filter_dict = {"user_id": current_user.id}
if document_id:
    filter_dict["document_id"] = document_id
```

- **Chroma**: `where={"user_id": 123, "document_id": 456}`
- **pgvector**: `WHERE metadata->>'user_id' = '123' AND metadata->>'document_id' = '456'`

---

## 📁 Estrutura de Arquivos Locais (Desenvolvimento)

```
aai/
├── app.db                 # SQLite — usuários, documentos, chats
├── chroma_db/             # ChromaDB — vetores (collections por usuário)
│   ├── chroma.sqlite3
│   └── <uuid>/
├── uploads/               # Arquivos originais
│   └── {user_id}/
│       ├── uuid_arquivo.pdf
│       └── ...
└── .env.local             # DATABASE_URL=sqlite:///./app.db + VECTOR_STORE=chroma
```

---

## 🚀 Migração SQLite → Supabase (Quando Quiser)

```bash
# 1. Exportar schema + dados do SQLite
sqlite3 app.db .dump > dump.sql

# 2. Ajustar dump para PostgreSQL (tipos, serial, etc.)
#    Ou usar pgloader:
pgloader sqlite:///./app.db postgresql://user:pass@host:5432/db

# 3. Vetores: re-indexar documentos no Supabase via script
python -m scripts.reindex_vectors --target pgvector
```

> **Dica**: Como o schema SQLAlchemy é idêntico, a migração relacional é direta. Os vetores precisam ser re-gerados (embeddings dependem do modelo).

---

## ✅ Checklist de Validação

| Item | Status |
|------|--------|
| SQLAlchemy models funcionam em SQLite e PostgreSQL | ✅ Já pronto |
| `core/database.py` usa `DATABASE_URL` única | ✅ Já pronto |
| `core/rag.py` tem factory `get_vector_store()` | 📝 A implementar |
| `ChromaVectorStore` implementa interface | 📝 A implementar |
| `PgVectorStore` implementa interface | 📝 A implementar |
| Isolamento por `user_id` em ambas | 📝 A implementar |
| Docker Compose com `pgvector/pgvector:pg16` | 📝 Atualizar |
| `.env.example` documenta ambas configurações | 📝 Criar |
| Script de migração SQLite → Supabase | 📝 Opcional |

---

## 🎯 Próximos Passos (Se Aprovado)

1. **Atualizar `requirements.txt`** com `langchain-chroma`, `langchain-postgres`
2. **Refatorar `core/rag.py`** para usar `VectorStore` factory
3. **Atualizar `docker-compose2.yml`** com serviço `postgres`
4. **Criar `.env.example`** documentando as duas configurações
5. **Testar localmente** com `VECTOR_STORE=chroma` + SQLite
6. **Testar no Supabase** com `VECTOR_STORE=pgvector` + PostgreSQL

---

## 📝 Notas Finais

- **O `app.db` NÃO é removido** — continua servindo para dev offline, testes, CI/CD.
- **Zero lock-in**: trocar de Chroma para pgvector é só mudar `VECTOR_STORE`.
- **Supabase Auth** pode substituir o JWT local no futuro (RLS nativo, OAuth, MFA).
- **Supabase Storage** substitui pasta `uploads/` para arquivos grandes em produção.

---

*Documento gerado em 2026-12-17 — aguardando aprovação para implementação.*