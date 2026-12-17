from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional
from core.database import get_db, SessionLocal
from core.deps import get_current_user
from repositories.document_repository import DocumentRepository
from models.document import Document
from schemas import document
from core.rag import save_uploaded_file, index_document
import os

router = APIRouter(prefix="/documents", tags=["Documents"])


def run_indexing(document_id: int) -> None:
    """Executa indexação em background com nova sessão de banco."""
    db = SessionLocal()
    try:
        doc = DocumentRepository.get_by_id(db, document_id)
        if doc:
            index_document(db, doc)
    finally:
        db.close()


@router.post("/upload", response_model=document.DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = Depends(),
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Upload de documento (PDF, TXT, CSV, DOCX, ODT)."""
    allowed_types = [
        "application/pdf",
        "text/plain",
        "text/csv",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.oasis.opendocument.text"
    ]
    
    if file.content_type not in allowed_types:
        raise HTTPException(400, "Tipo de arquivo não suportado. Use PDF, TXT, CSV, DOCX ou ODT.")
    
    content = await file.read()
    file_path = save_uploaded_file(content, file.filename, user.id)
    
    doc = Document(
        user_id=user.id,
        filename=os.path.basename(file_path),
        original_filename=file.filename,
        content_type=file.content_type,
        file_path=file_path,
        file_size=len(content)
    )
    
    DocumentRepository.create(db, doc)
    
    # Processa em background (indexação RAG) com nova sessão
    background_tasks.add_task(run_indexing, doc.id)
    
    return doc


@router.get("/", response_model=list[document.DocumentList])
def list_documents(
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Lista todos os documentos do usuário."""
    return DocumentRepository.get_by_user(db, user.id)


@router.get("/{document_id}", response_model=document.DocumentResponse)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Obtém um documento específico."""
    doc = DocumentRepository.get_by_id_and_user(db, document_id, user.id)
    if not doc:
        raise HTTPException(404, "Documento não encontrado")
    return doc


@router.delete("/{document_id}", response_model=document.DocumentDelete)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Deleta um documento."""
    doc = DocumentRepository.get_by_id_and_user(db, document_id, user.id)
    if not doc:
        raise HTTPException(404, "Documento não encontrado")
    
    # Remove arquivo físico
    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)
    
    DocumentRepository.delete(db, doc)
    return {"message": "Documento deletado com sucesso"}


@router.post("/{document_id}/reprocess")
def reprocess_document(
    document_id: int,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Reprocessa (reindexa) um documento para RAG."""
    doc = DocumentRepository.get_by_id_and_user(db, document_id, user.id)
    if not doc:
        raise HTTPException(404, "Documento não encontrado")
    
    try:
        index_document(db, doc)
        return {"message": "Documento reprocessado com sucesso"}
    except Exception as e:
        raise HTTPException(500, f"Erro ao reprocessar: {str(e)}")


@router.post("/rag/query", response_model=document.RAGResponse)
def rag_query(
    query: document.RAGQuery,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Consulta RAG nos documentos do usuário."""
    from core.rag import search_similar_chunks
    from core.ia import llmcall
    
    # Busca chunks similares
    results = search_similar_chunks(
        document_id=query.document_id,
        question=query.question,
        user_id=user.id,
        top_k=5
    )
    
    if not results:
        return {"answer": "Nenhum conteúdo relevante encontrado nos documentos.", "sources": []}
    
    # Constrói contexto
    context = "\n\n".join([r["content"] for r in results])
    
    # Gera resposta com LLM
    prompt = f"""Baseado no contexto abaixo, responda à pergunta em português.

Contexto:
{context}

Pergunta: {query.question}

Resposta:"""
    
    answer = llmcall(prompt)
    
    sources = [
        {"type": "document", "content": r["content"][:200], "similarity": r["similarity"]}
        for r in results
    ]
    
    return {"answer": answer, "sources": sources}