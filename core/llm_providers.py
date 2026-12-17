"""Fábrica de provedores de LLM: Ollama ou NVIDIA (NIM)."""

import os
from langchain_core.language_models.chat_models import BaseChatModel


def get_llm(provider: str | None = None) -> BaseChatModel:
    """Retorna uma instância do LLM conforme o provedor configurado.

    O provedor é lido da variável de ambiente ``LLM_PROVIDER`` quando não
    informado explicitamente. Valores aceitos: ``ollama`` (padrão) ou ``nvidia``.

    Variáveis de ambiente usadas:
    - ``LLM_PROVIDER``: ``ollama`` | ``nvidia``
    - ``OLLAMA_MODEL`` / ``OLLAMA_BASE_URL``: para o provedor Ollama
    - ``NVIDIA_API_KEY`` / ``NVIDIA_MODEL`` / ``NVIDIA_BASE_URL``: para o NVIDIA NIM
    """
    provider = (provider or os.getenv("LLM_PROVIDER", "ollama")).lower()

    if provider == "nvidia":
        from langchain_nvidia_ai_endpoints import ChatNVIDIA

        return ChatNVIDIA(
            model=os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b"),
            api_key=os.getenv("NVIDIA_API_KEY"),
            base_url=os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
            temperature=float(os.getenv("NVIDIA_TEMPERATURE", "0.7")),
        )

    # ollama (padrão)
    from langchain_ollama import ChatOllama

    return ChatOllama(
        model=os.getenv("OLLAMA_MODEL", "gemma4:e2b"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.7")),
    )


def get_embeddings(provider: str | None = None):
    """Retorna o modelo de embeddings conforme o provedor.

    - ``nvidia``: ``NVIDIAEmbeddings`` (requer NVIDIA_API_KEY)
    - ``ollama`` (padrão): ``OllamaEmbeddings``
    """
    provider = (provider or os.getenv("LLM_PROVIDER", "ollama")).lower()

    if provider == "nvidia":
        from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

        return NVIDIAEmbeddings(
            model=os.getenv("NVIDIA_EMBEDDING_MODEL", "nvidia/embed-qa-4"),
            api_key=os.getenv("NVIDIA_API_KEY"),
            base_url=os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        )

    from langchain_ollama import OllamaEmbeddings

    return OllamaEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "nomic-embed-text"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    )
