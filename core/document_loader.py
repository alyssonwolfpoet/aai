"""Seleção de loader de documentos por extensão."""

import os
from typing import Optional

from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
    CSVLoader,
    UnstructuredODTLoader,
    UnstructuredWordDocumentLoader,
    WebBaseLoader,
)


LOADER_BY_EXTENSION = {
    ".pdf": PyPDFLoader,
    ".txt": TextLoader,
    ".csv": CSVLoader,
    ".odt": UnstructuredODTLoader,
    ".docx": UnstructuredWordDocumentLoader,
}


def get_loader_for_file(file_path: str):
    """Retorna uma instância do loader apropriado para o arquivo."""
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    loader_class = LOADER_BY_EXTENSION.get(ext)
    if loader_class is None:
        raise ValueError(f"Extensão não suportada: {ext}")
    return loader_class(file_path)


def load_web(url: str):
    """Carrega o conteúdo de uma página web usando WebBaseLoader."""
    loader = WebBaseLoader(url)
    return loader.load()


SUPPORTED_EXTENSIONS = list(LOADER_BY_EXTENSION.keys())
