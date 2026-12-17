# Pensamentos e Arquitetura — Expansão do VisionLLM Math Solver

Este documento reúne todas as ideias discutidas para expansão do backend FastAPI existente. É um guia de planejamento ("pensar antes de implementar"). Nenhuma implementação deve começar até que o usuário aprove o plano.

---

## 1. Contexto Atual (Estado Base)

- **Workspace:** `c:\Users\Alysson\Downloads\docker\aai`
- **Stack:** Python 3.10+, FastAPI, SQLAlchemy, SQLite (`app.db`), Alembic
- **LLM atual:** Ollama (`gemma4:e2b`) via `langchain_ollama`
- **Estrutura modular:** `api/v1/` (routers), `core/` (business logic), `models/` (SQLAlchemy), `repositories/` (data access), `schemas/` (Pydantic)
- **Auth:** JWT com `OAuth2PasswordBearer`, roles USER/ADMIN, bcrypt
- **Endpoint LLM atual:** `POST /api/v1/llm` recebe `prompt: str`, chama `agentCall(prompt)` em `core/ia.py`, retorna `{"response": resposta}`
- **Ferramenta atual:** YouTube transcript via `YouTubeTranscriptApi`
- **Histórico:** lista global `history = []` em `core/ia.py`

---

## 2. Pilares de Expansão (6 Áreas)

### Pilar 1 — LangChain NVIDIA como opção adicional de LLM

**Objetivo:** Permitir escolher entre Ollama e NVIDIA (NIM) como provedor de LLM, mantendo a mesma interface de agente.

**Decisões de design:**
- Adicionar `langchain_nvidia` ao `requirements.txt`
- Criar fábrica de LLMs em `core/ia.py` (ou novo módulo `core/llm_providers.py`) que instancie `ChatOllama` ou `ChatNVIDIA` conforme configuração
- Variável de ambiente para selecionar provedor: `LLM_PROVIDER=ollama|nvidia`
- Variáveis de ambiente para NVIDIA: `NVIDIA_API_KEY`, `NVIDIA_MODEL` (ex: `meta/llama-3.1-8b-instruct`)
- Manter compatibilidade com o endpoint existente `/api/v1/llm`
- O agente (tool calling) deve funcionar com ambos os provedores

**Arquitetura sugerida:**
```
core/
  llm_providers.py   # fábrica: get_llm(provider) -> BaseChatModel
  ia.py              # agente usando get_llm()
```

### Pilar 2 — RAG Pipeline (pdf/txt/csv/odt/docx)

**Objetivo:** Permitir upload de documentos, indexação em vetor e consulta com recuperação (RAG).

**Decisões de design:**
- **Loaders por tipo:**
  - PDF: `PyPDFLoader` ou `UnstructuredPDFLoader` (langchain_community)
  - TXT: `TextLoader`
  - CSV: `CSVLoader`
  - ODT: `UnstructuredODTLoader`
  - DOCX: `UnstructuredWordDocumentLoader` ou `Docx2txtLoader`
- **Chunking:** `RecursiveCharacterTextSplitter` com tamanho configurável
- **Embeddings:** `HuggingFaceEmbeddings` (modelo local, gratuito) ou `NVIDIAEmbeddings`
- **Vector store:** `Chroma` (local, simples) ou `FAISS`
- **Fluxo RAG:** upload → salvar arquivo → extrair texto → chunk → embed → armazenar → recuperar → passar contexto ao LLM
- **Isolamento por usuário:** cada usuário tem sua própria coleção/prefixo no vector store

**Novos arquivos sugeridos:**
```
core/
  rag.py             # lógica de carregamento, chunking, embeddings, vector store
  document_loader.py # mapeamento extensão → loader
api/v1/
  documents.py       # rotas: upload, listar, deletar, consultar RAG
models/
  document.py        # SQLAlchemy Document (id, user_id, filename, path, upload_date)
schemas/
  document.py        # Pydantic schemas para Document
repositories/
  document_repository.py
```

### Pilar 3 — DuckDuckGo Internet Search via LangChain

**Objetivo:** Permitir que o agente faça buscas na internet usando DuckDuckGo.

**Decisões de design:**
- Adicionar `langchain_community` ao `requirements.txt`
- Usar `DuckDuckGoSearchRun` ou `DuckDuckGoSearchResults` de `langchain_community.tools`
- Adicionar como ferramenta ao agente existente em `core/ia.py`
- O agente decide quando usar busca (tool calling)
- Resultado da busca é injetado como contexto na resposta do LLM

### Pilar 4 — Upload/Delete de Arquivos com Isolamento por Usuário

**Objetivo:** Gerenciar arquivos enviados pelos usuários, garantindo que cada usuário só acesse seus próprios arquivos.

**Decisões de design:**
- Diretório de uploads: `uploads/{user_id}/`
- Endpoint `POST /api/v1/documents/upload` (multipart/form-data)
- Endpoint `GET /api/v1/documents` (listar apenas arquivos do usuário autenticado)
- Endpoint `DELETE /api/v1/documents/{document_id}` (apenas se owner)
- Middleware/dependência para verificar ownership antes de deletar
- Limite de tamanho e tipos de arquivo permitidos (configurável)
- Salvar metadados no SQLite (tabela `documents`)

### Pilar 5 — OCR/Vision para PDFs Escaneados/Imagem

**Objetivo:** Extrair texto de PDFs que são imagens (ex: livro de cálculo digitalizado como fotos de páginas).

**Decisões de design:**
- **Detecção de PDF escaneado:** usar PyMuPDF (`fitz`) ou `pdfplumber` para verificar se há texto selecionável; se não houver, acionar OCR
- **OCR:** `pytesseract` (requer Tesseract instalado no Windows) ou `easyocr`
- **Conversão PDF → imagem:** `pdf2image` + `poppler` (Windows) ou PyMuPDF render
- **Fluxo:** upload PDF → detectar se é escaneado → se sim, converter páginas para imagem → OCR → texto extraído → chunk → RAG
- **Bibliotecas:** `PyMuPDF`, `pdfplumber`, `pytesseract`, `pdf2image`, `Pillow`

**Nota sobre MarkItDown:** Microsoft MarkItDown pode converter PDFs, mas tem limitações para PDFs escaneados (não faz OCR nativamente). Usar MarkItDown como conversor auxiliar para PDFs com texto, e PyMuPDF/pdfplumber + OCR como fallback para escaneados.

### Pilar 6 — WebBaseLoader para Extração de Páginas Web

**Objetivo:** Carregar conteúdo de páginas web para uso no RAG ou como contexto do LLM.

**Decisões de design:**
- Usar `WebBaseLoader` de `langchain_community.document_loaders`
- Endpoint para receber URL, extrair conteúdo, indexar no vector store (mesmo pipeline RAG dos documentos)
- Tratamento de erros: página indisponível, bloqueio por robots, conteúdo dinâmico (JS) pode exigir `Playwright` ou `Selenium` como fallback
- Limitar domínio ou permitir lista branca (opcional, para segurança)

---

## 3. Estratégia de Fórmulas Matemáticas (LaTeX)

- O projeto envolve gráficos e fórmulas matemáticas
- Fórmulas devem ser representadas em **LaTeX** no retorno do LLM
- O frontend deve renderizar LaTeX (ex: KaTeX ou MathJax)
- O agente deve ser instruído (system prompt) a retornar fórmulas em LaTeX quando apropriado
- Exemplo: `$$E = mc^2$$` ou inline `$\int_a^b f(x) dx$`

---

## 4. Estratégia de Gráficos (Base64)

- Gráficos gerados pelo agente (ex: plot de funções) devem ser retornados como **imagens em base64**
- Formato: `data:image/png;base64,<base64_string>`
- O agente pode usar Python (matplotlib) para gerar o gráfico, salvar em buffer, converter para base64
- Retorno estruturado: texto + lista de imagens base64

---

## 5. Formato de Retorno para o Frontend (JSON Estruturado por Blocos)

Em vez de retornar apenas texto plano, o endpoint LLM deve retornar blocos estruturados:

```json
{
  "response": "texto da resposta",
  "blocks": [
    {"type": "text", "content": "..."},
    {"type": "latex", "content": "$$...$$"},
    {"type": "image", "content": "data:image/png;base64,..."},
    {"type": "code", "content": "...", "language": "python"}
  ],
  "sources": [
    {"type": "document", "name": "arquivo.pdf", "page": 3},
    {"type": "web", "url": "https://..."}
  ]
}
```

Isso permite que o frontend renderize texto, fórmulas, imagens e cite fontes de forma separada.

---

## 6. Novas Dependências (requirements.txt)

```
langchain_nvidia
langchain_community
chromadb
sentence-transformers
pypdf
unstructured[pdf,docx,odt]
docx2txt
pytesseract
pdf2image
PyMuPDF
pdfplumber
Pillow
beautifulsoup4
lxml
```

Nota: `pytesseract` requer Tesseract OCR instalado no Windows. `pdf2image` requer poppler.

---

## 7. Novos Arquivos e Módulos Sugeridos

```
core/
  llm_providers.py   # fábrica de LLMs (Ollama / NVIDIA)
  rag.py             # pipeline RAG (loaders, chunking, embeddings, vector store)
  document_loader.py # seleção de loader por extensão
  ocr.py             # detecção de PDF escaneado + OCR
  web_loader.py      # WebBaseLoader wrapper
api/v1/
  documents.py       # rotas de upload/listagem/deleção/consulta RAG
models/
  document.py        # modelo SQLAlchemy Document
schemas/
  document.py        # schemas Pydantic
repositories/
  document_repository.py
```

---

## 8. Fluxo de Implementação (Ordem Sugerida)

1. Criar `PENSAMENTOS_ARQUITETURA.md` (este documento) — **pendente de aprovação**
2. Atualizar `requirements.txt` com novas dependências
3. Criar `core/llm_providers.py` (fábrica Ollama/NVIDIA)
4. Atualizar `core/ia.py` para usar fábrica de LLMs + adicionar ferramenta DuckDuckGo
5. Criar modelos/schemas/repositórios para `Document`
6. Criar rotas `api/v1/documents.py` (upload/listar/deletar)
7. Criar `core/rag.py` e `core/document_loader.py`
8. Criar `core/ocr.py` para PDFs escaneados
9. Criar `core/web_loader.py` para WebBaseLoader
10. Integrar RAG ao endpoint LLM (contexto + fontes)
11. Ajustar retorno do LLM para blocos JSON estruturados (texto, LaTeX, base64, fontes)

---

## 9. Observações e Riscos

- **Windows:** Tesseract e poppler precisam de instalação manual no Windows para OCR e conversão PDF→imagem
- **Isolamento:** garantir que consultas RAG filtrem por `user_id` para não vazar documentos entre usuários
- **Histórico:** substituir lista global `history = []` por algo persistente ou por sessão (atual é global e não é seguro para múltiplos usuários)
- **Segurança:** validar URLs no WebBaseLoader (evitar SSRF), limitar tamanho de upload, validar tipos de arquivo
- **Performance:** embeddings locais podem ser lentos; considerar cache de embeddings

---

## 10. Próximo Passo Imediato

Aguardar aprovação do usuário sobre este documento antes de iniciar qualquer implementação. Após aprovação, começar pelo item 2 da seção 8 (atualizar `requirements.txt`).
