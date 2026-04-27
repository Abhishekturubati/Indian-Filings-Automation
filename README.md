# Structure-Aware Document Understanding with Agentic RAG for Indian Public Financial Filings

An end-to-end intelligent RAG (Retrieval-Augmented Generation) system purpose-built for Indian public company financial filings. The pipeline converts raw PDFs into structured Markdown, semantically chunks and indexes them, and answers user queries through an agentic orchestrator that routes between qualitative retrieval, deterministic math computation, and narrative generation.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Features](#features)
3. [System Architecture](#system-architecture)
4. [Project Structure](#project-structure)
5. [Pipeline Breakdown](#pipeline-breakdown)
6. [Installation](#installation)
7. [Configuration](#configuration)
8. [Running the Application](#running-the-application)
9. [API Reference](#api-reference)
10. [Technologies Used](#technologies-used)
11. [Future Improvements](#future-improvements)

---

## Project Overview

Indian public financial filings — quarterly results, annual reports, investor presentations — are dense, semi-structured documents packed with tables, narrative sections, and financial metrics expressed in Indian units (Lakhs/Crores). Generic RAG systems fail on these documents because they treat all text uniformly, losing the structural context of tables and the numeric precision required for financial reasoning.

This project solves that by building a **structure-aware ingestion pipeline** that separately handles tables and prose, and an **AgenticRAG orchestrator** that intelligently routes each user query to the right retrieval or computation strategy before synthesizing a verified answer.

---

## Features

| Feature | Description |
|---|---|
| PDF → Markdown Conversion | Uses Marker Engine to produce high-fidelity Markdown from financial PDFs |
| HTML Table Preprocessing | Flattens rowspan/colspan HTML tables from Marker output into clean Markdown tables |
| Structure-Aware Splitting | Separates document content into Table blocks and Text blocks before chunking |
| Semantic Chunking | Uses Chonkie SemanticChunker with OpenRouter embeddings for context-aware text chunks |
| Table Metadata Extraction | Extracts table title, surrounding context (1400/800 char neighbors), and linearizes table content |
| ChromaDB Vector Store | Persistent, cosine-similarity indexed store with session-level metadata filtering |
| AgenticRAG Orchestrator | Routes queries to qualitative retrieval, math engine, or narrative generation |
| Deterministic Math Engine | Handles arithmetic on financial figures, with automatic Lakhs/Crores unit normalization |
| Logic Gate | Detects unit scale mismatches before computation to prevent silent numeric errors |
| Multi-turn Chat with History | Rolling 10-message history passed to the backend for conversational context |
| Session Isolation | All indexed chunks and chat state are scoped per session ID |
| Background Ingestion | Heavy pipeline runs as a FastAPI background task; UI polls for completion |
| Streamlit UI | Gemini-inspired dark-theme chat interface with file upload and sidebar session history |

---

## System Architecture

```
Raw Indian Financial PDF
        │
        ▼
Marker Engine (PDF → Markdown)
        │
        ▼
HTML/Markdown Preprocessor
        │
        ▼
  Structure Splitter
    ┌───┴───┐
 Tables    Text
    │        │
    │        ▼
    │   SemanticChunker (Chonkie + OpenRouter Embeddings)
    │
    ▼
get_neighbor_text (1400/800 char context window)
TableMetadata Extraction
Semantic Table Linearization
        │
        └──────────────────┐
                           ▼
                  ChromaDB (Metadata-Filtered, Cosine Similarity)
                           │
                           ▼ Retrieved Context
User ──► AgenticRAG Orchestrator
              ┌────────────┼────────────────┐
              ▼            ▼                ▼
        Qualitative   Deterministic     Narrative
        Search Filing  Math Engine      Generation
                           │
                    Logic Gate
                    (Unit Scale Mismatch Check)
                           │
                    convert_financial_metrics
                    (Lakhs / Crores)
                           │
                           ▼
                    Verified Answer
```

---

## Project Structure

```
indian-filings-automation/
│
├── server.py               # FastAPI backend — upload, chat, status, clear endpoints
├── agentic_rag.py          # AgenticRAG orchestrator with tool routing logic
├── ingest_pipeline.py      # Full document ingestion pipeline (chunking + ChromaDB upsert)
├── chroma_store.py         # ChromaDB persistent client and collection definition
├── llm.py                  # OpenRouter embedding wrappers (Chonkie + ChromaDB EF)
├── preprocessing.py        # HTML table → Markdown conversion and document cleanup
├── pdf_converter.py        # Marker Engine PDF → Markdown script
├── prompts.py              # Prompt templates for all RAG and math reasoning steps
├── ui.py                   # Streamlit dark-theme chat UI
├── test.py                 # Quick API connectivity test
├── pyproject.toml          # Project dependencies
└── README.md
```

---

## Pipeline Breakdown

### 1. PDF Conversion (`pdf_converter.py`)
The Marker Engine converts raw financial PDFs to Markdown, preserving table structure as HTML and extracting embedded images (charts, graphs). Output is saved to the `markdowns/` directory.

### 2. Preprocessing (`preprocessing.py`)
The raw Marker output contains a mix of HTML tables and Markdown prose. The preprocessor normalizes escaped tags, converts `<img>` and `<page_number>` tags to Markdown equivalents, and most importantly **flattens complex HTML tables** — including those with `rowspan` and `colspan` attributes — into valid Markdown tables using a grid-fill algorithm.

### 3. Ingestion Pipeline (`ingest_pipeline.py`)
The cleaned Markdown is passed through the ingestion pipeline which:
- Dynamically extracts document metadata (company name, filing type, period)
- Splits the document into **Table blocks** and **Text blocks**
- For text blocks: applies Chonkie SemanticChunker for semantically coherent chunks
- For table blocks: extracts neighboring context text (up to 1400 chars before, 800 chars after), generates table metadata, and linearizes the table for embedding
- Upserts all chunks into ChromaDB with session-scoped metadata

### 4. Vector Store (`chroma_store.py`, `llm.py`)
ChromaDB is configured with a cosine-similarity HNSW index (`M=64`, `construction_ef=400`, `search_ef=200`) for high-recall retrieval. The embedding function uses `qwen/qwen3-embedding-8b` via OpenRouter (4096-dimensional vectors) — the same model for both ingestion and query to guarantee the same vector space.

### 5. AgenticRAG Orchestrator (`agentic_rag.py`)
On each user query, the orchestrator decides the retrieval and reasoning strategy:
- **Qualitative queries** (e.g., "What are the key risks?") → semantic search over text chunks
- **Table/data queries** (e.g., "What was revenue in Q3?") → metadata-filtered table retrieval with neighbor context
- **Math queries** (e.g., "What is the YoY growth in EBITDA?") → retrieved figures fed into the Deterministic Math Engine, with a Logic Gate checking for Lakhs/Crores unit mismatches before calculation
- **Narrative queries** → synthesized from retrieved context into a coherent answer

### 6. API Server (`server.py`)
FastAPI exposes four endpoints. File ingestion is handled as a **background task** so the UI does not time out on large documents. A polling endpoint (`/status/{session_id}`) lets the UI track ingestion progress. All vector store operations are session-scoped for multi-user isolation.

### 7. UI (`ui.py`)
A Gemini-inspired Streamlit interface with a dark theme, sidebar session history, multi-file upload, and a floating chat input bar. The frontend polls the backend for ingestion status and maintains a rolling 10-message conversation history sent with each chat request.

---

## Installation

### Prerequisites
- Python 3.10+
- An [OpenRouter](https://openrouter.ai) API key

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/indian-filings-automation.git
cd indian-filings-automation

# 2. Install Python dependencies
pip install -e .

# 3. (Optional) Install Marker for PDF conversion
pip install marker-pdf
```

---

## Configuration

Create a `.env` file in the project root:

```env
OPENROUTER_API_KEY=your_openrouter_api_key_here
```

The system uses `qwen/qwen3-embedding-8b` for embeddings and expects a compatible LLM model to be configured in `agentic_rag.py` and `prompts.py`. Update the model IDs there to match your preferred OpenRouter-hosted models.

---

## Running the Application

### Step 1 — Convert your PDF (one-time per document)

```bash
python pdf_converter.py
```

Edit `pdf_path` and `output_path` inside the script to point to your PDF and desired output location.

### Step 2 — Preprocess the Markdown

```bash
python preprocessing.py
```

Edit the input/output file paths at the bottom of the script as needed.

### Step 3 — Start the FastAPI backend

```bash
python server.py
```

The API will be available at `http://localhost:8000`.

### Step 4 — Start the Streamlit UI

```bash
streamlit run ui.py
```

Open `http://localhost:8501` in your browser. Upload a preprocessed Markdown file through the chat input bar and start querying.

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/upload` | Upload a Markdown document; triggers background ingestion |
| `GET` | `/status/{session_id}` | Poll ingestion status (`Starting`, `Processing`, `Ready`, `Error`) |
| `POST` | `/chat` | Submit a query with session ID and conversation history |
| `POST` | `/clear` | Delete all ChromaDB chunks for a given session |

### Chat Request Body

```json
{
  "query": "What was Airtel's EBITDA margin in Q3 FY25?",
  "session_id": "uuid-string",
  "history": [
    { "role": "user", "content": "..." },
    { "role": "assistant", "content": "..." }
  ]
}
```

---

## Technologies Used

| Layer | Technology |
|---|---|
| PDF Conversion | Marker Engine (`marker-pdf`) |
| Semantic Chunking | Chonkie (`SemanticChunker`) |
| Embeddings | `qwen/qwen3-embedding-8b` via OpenRouter |
| Vector Store | ChromaDB (persistent, cosine HNSW) |
| LLM Inference | OpenRouter API (OpenAI-compatible) |
| Backend Framework | FastAPI + Uvicorn |
| Frontend | Streamlit |
| HTML Parsing | BeautifulSoup4 |
| Config Management | python-dotenv |

---

## Future Improvements

- Support for multi-document cross-filing queries (e.g., compare two companies' filings)
- Automatic Lakhs/Crores/Millions normalization across heterogeneous filings
- Chart and image understanding using vision models on Marker-extracted images
- Structured output generation (Excel / JSON export of extracted financial tables)
- Evaluation harness with financial QA benchmarks for retrieval and math accuracy
- Cloud deployment with persistent user accounts and filing library management
