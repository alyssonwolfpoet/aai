"""Agente de IA com suporte a múltiplos provedores de LLM e ferramentas (LangChain v1)."""

import os
import re
from typing import List, Dict, Any, Optional

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import AIMessage, HumanMessage
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from dotenv import load_dotenv
from youtube_transcript_api import YouTubeTranscriptApi
from langchain.tools import tool

from core.llm_providers import get_llm
from core.tools import TOOLS, web_search, load_web_page
from repositories.chat_repository import ChatRepository
from core.database import get_db

load_dotenv()


# ============================================================================
# Ferramenta: Transcrição do YouTube
# ============================================================================
@tool
def youtube(video_id: str) -> str:
    """
    Busca a transcrição de um vídeo do YouTube.

    IMPORTANTE:
    O agente deve enviar somente o ID do vídeo.

    Exemplo correto:
    21G-hvykfVo

    Exemplo errado:
    https://youtu.be/21G-hvykfVo
    """
    print("\n\nBuscando transcrição do YouTube...")
    try:
        transcript = YouTubeTranscriptApi().fetch(
            video_id,
            languages=["pt", "en"]
        )
        texto = " ".join([item.text for item in transcript])
        if not texto.strip():
            return "Não foi encontrada transcrição para este vídeo."
        return f"Transcrição encontrada:\n\n{texto}"
    except Exception as e:
        return f"Erro ao buscar transcrição do vídeo: {str(e)}"


# Lista de ferramentas do agente (YouTube + ferramentas de core/tools.py)
AGENT_TOOLS = [youtube] + TOOLS


# ============================================================================
# Instância do LLM via fábrica
# ============================================================================
_llm: Optional[BaseChatModel] = None
_agent = None


def get_agent_llm() -> BaseChatModel:
    """Retorna o LLM do agente (instância única, criada sob demanda)."""
    global _llm
    if _llm is None:
        _llm = get_llm()
    return _llm


def get_agent():
    """Retorna instância singleton do agente."""
    global _agent
    if _agent is None:
        _agent = create_agent(
            model=get_agent_llm(),
            tools=AGENT_TOOLS,
            system_prompt=AGENT_SYSTEM_PROMPT
        )
    return _agent


# ============================================================================
# Histórico de conversa (do banco de dados)
# ============================================================================
def get_history_from_db(conversation_id: int, user_id: int, limit: int = 20) -> List:
    """Reconstrói histórico a partir do banco de dados."""
    db = next(get_db())
    try:
        messages = ChatRepository.get_messages(db, conversation_id)
        history = []
        for msg in messages[-limit:]:
            if msg.role == "user":
                history.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                history.append(AIMessage(content=msg.content))
        return history
    finally:
        db.close()


# ============================================================================
# Prompts
# ============================================================================
AGENT_SYSTEM_PROMPT = """Você é um assistente em português do Brasil.

Regras obrigatórias:

1. Nunca invente conteúdo.
2. Se o usuário enviar link do YouTube ou pedir resumo de vídeo, use a ferramenta youtube.
3. Se precisar de informações atualizadas da internet, use a ferramenta web_search.
4. Se o usuário fornecer uma URL de página web, use load_web_page para extrair o conteúdo.
5. Para cálculos matemáticos, use a ferramenta calculator.
6. Sempre retorne fórmulas matemáticas em LaTeX (ex: $$E = mc^2$$ ou $\\int_a^b f(x) dx$).
7. Nunca responda apenas com um ID de vídeo.

Você tem acesso às seguintes ferramentas: youtube, web_search, load_web_page, generate_pdf, generate_excel, calculator, current_datetime, transcribe_audio.
"""

CHAIN_SYSTEM_PROMPT = """Você é um assistente que responde em PT-BR de forma simples e direta.
Use o histórico para contexto. Retorne fórmulas matemáticas em LaTeX quando apropriado.
"""


def _build_chain_prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages([
        ("system", CHAIN_SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="history"),
        ("human", "{input}")
    ])


# ============================================================================
# Execução do agente (com tool calling) - LangChain v1 API
# ============================================================================
def agentCall(user_input: str, session_id: str = "default") -> str:
    """Executa o agente com ferramentas e retorna a resposta em texto.
    
    Para compatibilidade, aceita session_id mas usa agente singleton.
    """
    agent = get_agent()
    
    # Para session_id no formato "user_{id}_conv_{conv_id}", extrai conversation_id
    conversation_id = None
    if "_conv_" in session_id:
        try:
            conversation_id = int(session_id.split("_conv_")[-1])
        except (ValueError, IndexError):
            pass
    
    # Reconstrói histórico do banco se tiver conversation_id
    messages = []
    if conversation_id:
        # Extrai user_id do session_id
        user_id = None
        if session_id.startswith("user_"):
            try:
                user_id = int(session_id.split("_")[1])
            except (ValueError, IndexError):
                pass
        
        if user_id:
            history = get_history_from_db(conversation_id, user_id)
            messages.extend(history)
    
    messages.append(("human", user_input))

    result = agent.invoke({"messages": messages})

    # Extrai a última mensagem do resultado
    output = ""
    if "messages" in result and result["messages"]:
        last_msg = result["messages"][-1]
        output = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    return output


# ============================================================================
# Execução simples (sem ferramentas)
# ============================================================================
def llmcall(user_input: str, session_id: str = "default") -> str:
    """Executa o LLM sem ferramentas e retorna a resposta em texto."""
    llm = get_agent_llm()
    chain = _build_chain_prompt() | llm

    # Reconstrói histórico do banco se possível
    history = []
    conversation_id = None
    if "_conv_" in session_id:
        try:
            conversation_id = int(session_id.split("_conv_")[-1])
        except (ValueError, IndexError):
            pass
    
    if conversation_id:
        user_id = None
        if session_id.startswith("user_"):
            try:
                user_id = int(session_id.split("_")[1])
            except (ValueError, IndexError):
                pass
        
        if user_id:
            history = get_history_from_db(conversation_id, user_id)

    result = chain.invoke({
        "input": user_input,
        "history": history
    })

    content = result.content if hasattr(result, "content") else str(result)
    return content


# ============================================================================
# Retorno estruturado por blocos (texto, latex, image, code + fontes)
# ============================================================================
def _extract_blocks(text: str) -> List[Dict[str, Any]]:
    """Extrai blocos de LaTeX e código de um texto, retornando lista de blocos."""
    blocks: List[Dict[str, Any]] = []

    latex_block_pattern = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
    latex_inline_pattern = re.compile(r"\$(.*?)\$", re.DOTALL)
    code_block_pattern = re.compile(r"```(\w+)?\n(.*?)\n```", re.DOTALL)

    matches: List[tuple] = []

    for m in latex_block_pattern.finditer(text):
        matches.append((m.start(), "latex", m.group(1), None))
    for m in latex_inline_pattern.finditer(text):
        matches.append((m.start(), "latex", m.group(1), None))
    for m in code_block_pattern.finditer(text):
        lang = m.group(1) or "text"
        matches.append((m.start(), "code", m.group(2), lang))

    matches.sort(key=lambda x: x[0])

    seen_ranges: List[tuple] = []
    for pos, btype, content, lang in matches:
        overlap = any(pos < end and pos + len(content) > start for start, end in seen_ranges)
        if overlap:
            continue
        seen_ranges.append((pos, pos + len(content)))
        block: Dict[str, Any] = {"type": btype, "content": content}
        if lang:
            block["language"] = lang
        blocks.append(block)

    return blocks


def _extract_sources(text: str) -> List[Dict[str, str]]:
    """Extrai URLs mencionadas no texto como fontes."""
    urls = re.findall(r"https?://[^\s\)]+", text)
    sources = []
    for url in urls:
        url = url.rstrip(".,);")
        sources.append({"type": "web", "url": url})
    return sources


def agentCall_structured(
    user_input: str,
    session_id: str = "default",
    use_rag: bool = False,
    document_id: Optional[int] = None,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Executa o agente e retorna um dicionário estruturado com blocos e fontes.

    Retorno:
    {
        "response": str,
        "blocks": [{"type": "text"|"latex"|"image"|"code", "content": str, ...}],
        "sources": [{"type": "web"|"document", "url"/"name": str, ...}]
    }
    """
    agent = get_agent()
    
    conversation_id = None
    if "_conv_" in session_id:
        try:
            conversation_id = int(session_id.split("_conv_")[-1])
        except (ValueError, IndexError):
            pass
    
    # Reconstrói histórico do banco
    messages = []
    if conversation_id and user_id:
        history = get_history_from_db(conversation_id, user_id)
        messages.extend(history)
    
    messages.append(("human", user_input))

    result = agent.invoke({"messages": messages})

    output = ""
    if "messages" in result and result["messages"]:
        last_msg = result["messages"][-1]
        output = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

    blocks = _extract_blocks(output)

    text_parts = re.sub(r"\$\$.*?\$\$", " ", output, flags=re.DOTALL)
    text_parts = re.sub(r"\$.*?\$", " ", text_parts, flags=re.DOTALL)
    text_parts = re.sub(r"```.*?```", " ", text_parts, flags=re.DOTALL)
    text_parts = text_parts.strip()
    if text_parts:
        blocks.insert(0, {"type": "text", "content": text_parts})

    sources = _extract_sources(output)

    return {
        "response": output,
        "blocks": blocks,
        "sources": sources,
    }