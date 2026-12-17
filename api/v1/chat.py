from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, List
from core.database import get_db
from core.deps import get_current_user
from repositories.chat_repository import ChatRepository
from models.chat import Conversation, Message
from schemas import chat
from core.ia import agentCall_structured, llmcall
from core.rag import search_similar_chunks

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/conversations", response_model=chat.ConversationResponse)
def create_conversation(
    conv: chat.ConversationCreate,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Cria uma nova conversa."""
    conversation = ChatRepository.create_conversation(db, user.id, conv.title)
    return conversation


@router.get("/conversations", response_model=List[chat.ConversationResponse])
def list_conversations(
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Lista todas as conversas do usuário."""
    return ChatRepository.get_conversations_by_user(db, user.id)


@router.get("/conversations/{conversation_id}", response_model=chat.ConversationResponse)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Obtém uma conversa específica com suas mensagens."""
    conversation = ChatRepository.get_conversation(db, conversation_id, user.id)
    if not conversation:
        raise HTTPException(404, "Conversa não encontrada")
    return conversation


@router.get("/conversations/{conversation_id}/messages", response_model=List[chat.MessageResponse])
def get_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Lista mensagens de uma conversa."""
    conversation = ChatRepository.get_conversation(db, conversation_id, user.id)
    if not conversation:
        raise HTTPException(404, "Conversa não encontrada")
    return ChatRepository.get_messages(db, conversation_id)


@router.patch("/conversations/{conversation_id}")
def update_conversation_title(
    conversation_id: int,
    title: str,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Atualiza o título da conversa."""
    conversation = ChatRepository.get_conversation(db, conversation_id, user.id)
    if not conversation:
        raise HTTPException(404, "Conversa não encontrada")
    ChatRepository.update_title(db, conversation, title)
    return {"message": "Título atualizado"}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Deleta uma conversa."""
    conversation = ChatRepository.get_conversation(db, conversation_id, user.id)
    if not conversation:
        raise HTTPException(404, "Conversa não encontrada")
    ChatRepository.delete_conversation(db, conversation)
    return {"message": "Conversa deletada"}


@router.post("/send", response_model=chat.ChatResponse)
def send_message(
    request: chat.ChatRequest,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Envia mensagem e recebe resposta da IA (com ou sem RAG)."""
    
    # Obtém ou cria conversa
    if request.conversation_id:
        conversation = ChatRepository.get_conversation(db, request.conversation_id, user.id)
        if not conversation:
            raise HTTPException(404, "Conversa não encontrada")
    else:
        conversation = ChatRepository.create_conversation(db, user.id)
    
    # Salva mensagem do usuário
    user_msg = ChatRepository.add_message(db, conversation.id, "user", request.message)
    
    # Prepara contexto RAG se solicitado
    rag_context = ""
    sources = []
    
    if request.use_rag:
        results = search_similar_chunks(
            document_id=request.document_id,
            question=request.message,
            user_id=user.id,
            top_k=5
        )
        if results:
            rag_context = "\n\nContexto dos documentos:\n" + "\n\n".join([r["content"] for r in results])
            sources = [
                {"type": "document", "content": r["content"][:200], "similarity": r["similarity"]}
                for r in results
            ]
    
    # Constrói prompt com histórico
    history = ChatRepository.get_messages(db, conversation.id)
    history_text = "\n".join([f"{m.role}: {m.content}" for m in history[-10:]])  # últimas 10 msgs
    
    # Prompt final
    if request.use_rag and rag_context:
        prompt = f"""Histórico da conversa:
{history_text}

{rag_context}

Usuário: {request.message}

Responda em português baseando-se no contexto acima quando relevante."""
    else:
        prompt = f"""Histórico da conversa:
{history_text}

Usuário: {request.message}

Responda em português."""
    
    # Chama LLM (usa agentCall_structured para resposta estruturada)
    try:
        result = agentCall_structured(
            user_input=prompt,
            session_id=f"user_{user.id}_conv_{conversation.id}",
            use_rag=request.use_rag,
            document_id=request.document_id,
            user_id=user.id
        )
        response_text = result.get("response", "")
        blocks = result.get("blocks", [])
        rag_sources = result.get("sources", [])
        sources.extend(rag_sources)
    except Exception as e:
        # Fallback para llmcall simples
        response_text = llmcall(prompt, session_id=f"user_{user.id}_conv_{conversation.id}")
        blocks = [{"type": "text", "content": response_text}]
    
    # Salva resposta do assistente
    assistant_msg = ChatRepository.add_message(db, conversation.id, "assistant", response_text)
    
    return chat.ChatResponse(
        response=response_text,
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
        sources=sources
    )


@router.post("/send-simple", response_model=chat.ChatResponse)
def send_simple_message(
    request: chat.ChatRequest,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """Envia mensagem simples (sem agente, apenas LLM direto)."""
    
    if request.conversation_id:
        conversation = ChatRepository.get_conversation(db, request.conversation_id, user.id)
        if not conversation:
            raise HTTPException(404, "Conversa não encontrada")
    else:
        conversation = ChatRepository.create_conversation(db, user.id)
    
    ChatRepository.add_message(db, conversation.id, "user", request.message)
    
    history = ChatRepository.get_messages(db, conversation.id)
    history_text = "\n".join([f"{m.role}: {m.content}" for m in history[-10:]])
    
    prompt = f"""Histórico:
{history_text}

Usuário: {request.message}

Responda em português."""
    
    response_text = llmcall(prompt, session_id=f"user_{user.id}_conv_{conversation.id}")
    
    assistant_msg = ChatRepository.add_message(db, conversation.id, "assistant", response_text)
    
    return chat.ChatResponse(
        response=response_text,
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
        sources=[]
    )