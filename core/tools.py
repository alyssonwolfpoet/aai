"""Ferramentas de IA: busca web (DuckDuckGo), carregamento de páginas, geração de PDF/Excel,
calculadora, data/hora e transcrição de áudio (faster-whisper)."""

import os
import io
import datetime
from typing import List, Optional

from langchain.tools import tool
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_community.document_loaders import WebBaseLoader
from langchain_core.documents import Document as LCDocument

# --- Geração de PDF ---
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

# --- Geração de Excel ---
import openpyxl

# --- Transcrição de áudio ---
#from faster_whisper import WhisperModel


# ============================================================================
# Ferramenta: Busca Web (DuckDuckGo)
# ============================================================================
@tool
def web_search(query: str) -> str:
    """Busca informações atualizadas na internet usando DuckDuckGo.
    Use quando o usuário pedir pesquisas, notícias, fatos recentes ou qualquer coisa
    que não esteja nos documentos enviados."""
    try:
        search = DuckDuckGoSearchRun()
        results = search.run(query)
        return results if results else "Nenhum resultado encontrado."
    except Exception as e:
        return f"Erro na busca web: {str(e)}"


# ============================================================================
# Ferramenta: Carregar página web
# ============================================================================
@tool
def load_web_page(url: str) -> str:
    """Carrega o conteúdo de uma página web (URL) e retorna o texto extraído.
    Use quando o usuário fornecer um link e quiser resumir ou extrair informações."""
    try:
        loader = WebBaseLoader(url)
        docs = loader.load()
        if not docs:
            return "Não foi possível extrair conteúdo da página."
        texto = "\n\n".join(doc.page_content for doc in docs)
        return texto[:8000]  # limita tamanho
    except Exception as e:
        return f"Erro ao carregar página web: {str(e)}"


# ============================================================================
# Ferramenta: Gerar PDF
# ============================================================================
@tool
def generate_pdf(text: str, filename: str = "documento.pdf") -> str:
    """Gera um arquivo PDF a partir de um texto e retorna o caminho do arquivo."""
    try:
        output_dir = os.path.join(os.getcwd(), "generated")
        os.makedirs(output_dir, exist_ok=True)
        file_path = os.path.join(output_dir, filename)

        doc = SimpleDocTemplate(file_path, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []

        for paragraph in text.split("\n\n"):
            story.append(Paragraph(paragraph, styles["Normal"]))
            story.append(Spacer(1, 12))

        doc.build(story)
        return f"PDF gerado com sucesso: {file_path}"
    except Exception as e:
        return f"Erro ao gerar PDF: {str(e)}"


# ============================================================================
# Ferramenta: Gerar Excel
# ============================================================================
@tool
def generate_excel(data_json: str, filename: str = "planilha.xlsx") -> str:
    """Gera um arquivo Excel a partir de um JSON (lista de listas ou lista de dicionários).
    Exemplo de data_json: '[["Nome", "Idade"], ["Ana", 20], ["João", 22]]'
    ou '[{"Nome": "Ana", "Idade": 20}, {"Nome": "João", "Idade": 22}]'
    """
    try:
        import json

        output_dir = os.path.join(os.getcwd(), "generated")
        os.makedirs(output_dir, exist_ok=True)
        file_path = os.path.join(output_dir, filename)

        data = json.loads(data_json)
        wb = openpyxl.Workbook()
        ws = wb.active

        if isinstance(data, list) and len(data) > 0:
            if isinstance(data[0], dict):
                headers = list(data[0].keys())
                ws.append(headers)
                for row in data:
                    ws.append([row.get(h) for h in headers])
            else:
                for row in data:
                    ws.append(row)

        wb.save(file_path)
        return f"Excel gerado com sucesso: {file_path}"
    except Exception as e:
        return f"Erro ao gerar Excel: {str(e)}"


# ============================================================================
# Ferramenta: Calculadora
# ============================================================================
@tool
def calculator(expression: str) -> str:
    """Calcula uma expressão matemática simples. Use para contas básicas."""
    try:
        # Avaliação restrita para segurança (apenas operadores matemáticos básicos)
        allowed = set("0123456789+-*/().% ")
        if not all(c in allowed for c in expression):
            return "Expressão contém caracteres não permitidos."
        result = eval(expression, {"__builtins__": {}}, {})
        return f"Resultado: {result}"
    except Exception as e:
        return f"Erro no cálculo: {str(e)}"


# ============================================================================
# Ferramenta: Data e Hora
# ============================================================================
@tool
def current_datetime(_: str = "") -> str:
    """Retorna a data e hora atual."""
    return datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")


# ============================================================================
# Ferramenta: Transcrição de áudio (faster-whisper)
# ============================================================================
_whisper_model = None


def _get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        _whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
    return _whisper_model


@tool
def transcribe_audio(audio_path: str) -> str:
    """Transcreve um arquivo de áudio (mp3, wav, etc.) usando faster-whisper.
    Recebe o caminho do arquivo de áudio."""
    try:
        model = _get_whisper_model()
        segments, _ = model.transcribe(audio_path, language="pt")
        texto = " ".join(seg.text for seg in segments)
        return texto if texto.strip() else "Não foi possível transcrever o áudio."
    except Exception as e:
        return f"Erro na transcrição: {str(e)}"


# Lista de todas as ferramentas disponíveis para o agente
TOOLS = [
    web_search,
    load_web_page,
    generate_pdf,
    generate_excel,
    calculator,
    current_datetime,
    transcribe_audio,
]
