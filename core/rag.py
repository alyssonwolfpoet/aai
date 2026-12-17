"""Pipeline RAG: carregamento, chunking, embeddings e consulta vetorial com pgvector."""

import os
import uuid
from typing import List, Optional

from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
    CSVLoader,
    UnstructuredODTLoader,
    UnstructuredWordDocumentLoader,
    WebBaseLoader,
)
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document as LCDocument

from core.database import SessionLocal, engine, DATABASE_URL
from models.document import Document
from repositories.document_repository import DocumentRepository

# Diretório de uploads
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Extensões suportadas e seus loaders
LOADER_BY_EXTENSION = {
    ".pdf": PyPDFLoader,
    ".txt": TextLoader,
    ".csv": CSVLoader,
    ".odt": UnstructuredODTLoader,
    ".docx": UnstructuredWordDocumentLoader,
}

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
EMBEDDING_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")


def get_embeddings():
    """Retorna o modelo de embeddings via Ollama (nomic-embed-text por padrão)."""
    return OllamaEmbeddings(model=EMBEDDING_MODEL, base_url=EMBEDDING_BASE_URL)


def get_loader(file_path: str):
    """Retorna o loader apropriado com base na extensão do arquivo."""
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    loader_class = LOADER_BY_EXTENSION.get(ext)
    if not loader_class:
        raise ValueError(f"Tipo de arquivo não suportado: {ext}")
    return loader_class(file_path)


def load_and_split(file_path: str) -> List[LCDocument]:
    """Carrega o documento e divide em chunks."""
    loader = get_loader(file_path)
    docs = loader.load()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    return splitter.split_documents(docs)


def save_uploaded_file(file_content: bytes, original_filename: str, user_id: int) -> str:
    """Salva o arquivo enviado no diretório de uploads do usuário e retorna o caminho."""
    user_dir = os.path.join(UPLOAD_DIR, str(user_id))
    os.makedirs(user_dir, exist_ok=True)

    unique_name = f"{uuid.uuid4().hex}_{original_filename}"
    file_path = os.path.join(user_dir, unique_name)

    with open(file_path, "wb") as f:
        f.write(file_content)

    return file_path


def index_document(db: Session, document: Document) -> None:
    """Processa um documento: carrega, faz chunk, gera embeddings e armazena no pgvector."""
    from pgvector.sqlalchemy import Vector
    from sqlalchemy import Column

    file_path = document.file_path
    chunks = load_and_split(file_path)

    if not chunks:
        return

    embeddings = get_embeddings()
    texts = [chunk.page_content for chunk in chunks]
    vectors = embeddings.embed_documents(texts)

    # Armazena os chunks e vetores em uma tabela auxiliar de chunks
    # Usamos uma tabela dinâmica por documento para isolamento simples
    # Em produção, considere uma tabela unificada com coluna user_id e document_id
    _store_chunks_in_pgvector(document.id, chunks, vectors)

    DocumentRepository.mark_processed(db, document.id)


def _store_chunks_in_pgvector(document_id: int, chunks: List[LCDocument], vectors: List[List[float]]) -> None:
    """Armazena chunks e vetores no PostgreSQL com pgvector."""
    import psycopg2
    from psycopg2.extras import execute_values

    db_url = DATABASE_URL
    if not db_url.startswith("postgresql"):
        # SQLite não suporta pgvector nativamente; armazena apenas metadados
        return

    conn = psycopg2.connect(db_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id SERIAL PRIMARY KEY,
                    document_id INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    embedding vector(768),
                    metadata JSONB DEFAULT '{}'
                )
                """
            )
            cur.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))

            rows = [
                (document_id, i, chunk.page_content, str(vec), chunk.metadata or {})
                for i, (chunk, vec) in enumerate(zip(chunks, vectors))
            ]
            execute_values(
                cur,
                "INSERT INTO document_chunks (document_id, chunk_index, content, embedding, metadata) VALUES %s",
                rows,
            )
        conn.commit()
    finally:
        conn.close()


def search_similar_chunks(
    document_id: Optional[int], question: str, user_id: int, top_k: int = 5
) -> List[dict]:
    """Busca chunks semanticamente similares à pergunta."""
    db_url = DATABASE_URL
    results: List[dict] = []

    if not db_url.startswith("postgresql"):
        return results

    import psycopg2

    embeddings = get_embeddings()
    query_vector = embeddings.embed_query(question)

    conn = psycopg2.connect(db_url)
    try:
        with conn.cursor() as cur:
            if document_id:
                cur.execute(
                    """
                    SELECT content, metadata, 1 - (embedding <=> %s::vector) AS similarity
                    FROM document_chunks
                    WHERE document_id = %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (str(query_vector), document_id, str(query_vector), top_k),
                )
            else:
                # Busca em todos os documentos do usuário (precisaria de join com documents)
                cur.execute(
                    """
                    SELECT dc.content, dc.metadata, 1 - (dc.embedding <=> %s::vector) AS similarity
                    FROM document_chunks dc
                    JOIN documents d ON d.id = dc.document_id
                    WHERE d.user_id = %s
                    ORDER BY dc.embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (str(query_vector), user_id, str(query_vector), top_k),
                )
            for row in cur.fetchall():
                results.append(
                    {
                        "content": row[0],
                        "metadata": row[1] or {},
                        "similarity": float(row[2]) if row[2] is not None else 0.0,
                    }
                )
    finally:
        conn.close()

    return results
