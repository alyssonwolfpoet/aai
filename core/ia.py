"""Agente de IA com suporte a múltiplos provedores de LLM e ferramentas."""

import os
import re
from typing import List, Dict, Any, Optional

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import AIMessage, HumanMessage
from langchain.agents import create_tool_calling_agent, AgentExecutor
from langchain_core.language_models.chat_models import BaseChatModel
from dotenv import load_dotenv
from youtube_transcript_api import YouTubeTranscriptApi
from langchain.tools import tool

from core.llm_providers import get_llm
from core.tools import TOOLS, web_search, load_web_page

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


def get_agent_llm() -> BaseChatModel:
    """Retorna o LLM do agente (instância única, criada sob demanda)."""
    global _llm
    if _llm is None:
        _llm = get_llm()
    return _llm


# ============================================================================
# Histórico de conversa (em memória, por sessão)
# ============================================================================
# Dicionário: session_id -> lista de mensagens
_histories: Dict[str, List] = {}


def get_history(session_id: str = "default") -> List:
    return _histories.setdefault(session_id, [])


def clear_history(session_id: str = "default") -> None:
    _histories[session_id] = []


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


def _build_agent_prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages([
        ("system", AGENT_SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="history"),
        ("human", "{input}")
    ])


def _build_chain_prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages([
        ("system", CHAIN_SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="history"),
        ("human", "{input}")
    ])


# ============================================================================
# Execução do agente (com tool calling)
# ============================================================================
def agentCall(user_input: str, session_id: str = "default") -> str:
    """Executa o agente com ferramentas e retorna a resposta em texto."""
    llm = get_agent_llm()
    llm_with_tools = llm.bind_tools(AGENT_TOOLS)

    agent = create_tool_calling_agent(
        llm=llm,
        tools=AGENT_TOOLS,
        prompt=_build_agent_prompt()
    )

    agent_executor = AgentExecutor(agent=agent, tools=AGENT_TOOLS, verbose=True)

    history = get_history(session_id)
    result = agent_executor.invoke({
        "input": user_input,
        "history": history
    })

    output = result.get("output", str(result))
    history.append(HumanMessage(content=user_input))
    history.append(AIMessage(content=output))

    return output


# ============================================================================
# Execução simples (sem ferramentas)
# ============================================================================
def llmcall(user_input: str, session_id: str = "default") -> str:
    """Executa o LLM sem ferramentas e retorna a resposta em texto."""
    llm = get_agent_llm()
    chain = _build_chain_prompt() | llm

    history = get_history(session_id)
    result = chain.invoke({
        "input": user_input,
        "history": history
    })

    content = result.content if hasattr(result, "content") else str(result)
    history.append(HumanMessage(content=user_input))
    history.append(AIMessage(content=content))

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
    llm = get_agent_llm()
    llm_with_tools = llm.bind_tools(AGENT_TOOLS)

    agent = create_tool_calling_agent(
        llm=llm,
        tools=AGENT_TOOLS,
        prompt=_build_agent_prompt()
    )

    agent_executor = AgentExecutor(agent=agent, tools=AGENT_TOOLS, verbose=True)

    history = get_history(session_id)
    result = agent_executor.invoke({
        "input": user_input,
        "history": history
    })

    output = result.get("output", str(result))
    history.append(HumanMessage(content=user_input))
    history.append(AIMessage(content=output))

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