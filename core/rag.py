"""Pipeline RAG: carregamento, chunking, embeddings e consulta vetorial com pgvector (langchain-postgres)."""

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
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document as LCDocument
from langchain_postgres import PGEngine, PGVectorStore
from sqlalchemy.orm import Session

from core.database import DATABASE_URL
from models.document import Document
from repositories.document_repository import DocumentRepository
from core.document_loader import get_loader_for_file

# Diretório de uploads
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
EMBEDDING_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# Cache do engine e vector store
_pg_engine = None
_vector_store = None


def get_embeddings():
    """Retorna o modelo de embeddings via Ollama (nomic-embed-text por padrão)."""
    return OllamaEmbeddings(model=EMBEDDING_MODEL, base_url=EMBEDDING_BASE_URL)


def load_and_split(file_path: str) -> List[LCDocument]:
    """Carrega o documento e divide em chunks."""
    loader = get_loader_for_file(file_path)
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


def _get_pg_engine():
    """Retorna instância singleton do PGEngine."""
    global _pg_engine
    if _pg_engine is None:
        # Converte URL para formato psycopg3
        connection_string = DATABASE_URL
        if connection_string.startswith("postgresql+psycopg2://"):
            connection_string = connection_string.replace("postgresql+psycopg2://", "postgresql+psycopg://")
        elif connection_string.startswith("postgresql://"):
            connection_string = connection_string.replace("postgresql://", "postgresql+psycopg://")
        
        _pg_engine = PGEngine.from_connection_string(url=connection_string)
    return _pg_engine


def _get_vector_store():
    """Retorna instância singleton do PGVectorStore."""
    global _vector_store
    if _vector_store is None:
        engine = _get_pg_engine()
        _vector_store = PGVectorStore.create(
            engine=engine,
            table_name="document_chunks",
            embedding_service=get_embeddings(),
        )
    return _vector_store


def init_vectorstore_table(vector_size: int = 768) -> None:
    """Inicializa a tabela de vector store (executar uma vez no startup)."""
    if not DATABASE_URL.startswith("postgresql"):
        return
    engine = _get_pg_engine()
    try:
        engine.init_vectorstore_table(
            table_name="document_chunks",
            vector_size=vector_size,
        )
    except Exception as e:
        # Tabela já existe - ignorar erro
        if "already exists" not in str(e).lower():
            raise


def index_document(db: Session, document: Document) -> None:
    """Processa um documento: carrega, faz chunk, gera embeddings e armazena no pgvector."""
    file_path = document.file_path
    chunks = load_and_split(file_path)

    if not chunks:
        return

    # Adiciona metadados do documento
    for i, chunk in enumerate(chunks):
        chunk.metadata = chunk.metadata or {}
        chunk.metadata.update({
            "document_id": document.id,
            "user_id": document.user_id,
            "chunk_index": i,
        })

    vector_store = _get_vector_store()
    vector_store.add_documents(chunks)

    DocumentRepository.mark_processed(db, document.id)


def search_similar_chunks(
    document_id: Optional[int], question: str, user_id: int, top_k: int = 5
) -> List[dict]:
    """Busca chunks semanticamente similares à pergunta."""
    if not DATABASE_URL.startswith("postgresql"):
        return []

    vector_store = _get_vector_store()
    
    # Filtro por documento ou usuário (SEMPRE filtrar por user_id)
    filter_dict = {"user_id": user_id}
    if document_id:
        filter_dict["document_id"] = document_id

    results = vector_store.similarity_search_with_score(
        question, k=top_k, filter=filter_dict
    )

    return [
        {
            "content": doc.page_content,
            "metadata": doc.metadata or {},
            "similarity": 1.0 - score if score <= 1.0 else 0.0,
        }
        for doc, score in results
    ]
