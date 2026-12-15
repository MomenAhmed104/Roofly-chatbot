# Roofly Chatbot

## Table of Contents

1. [Overview](#overview)
2. [Key Features](#key-features)
3. [Architecture](#architecture)
   - [Main Graph](#main-graph)
   - [UNITS Subgraph](#units-subgraph)
   - [RAG Subgraph](#rag-subgraph)
4. [Installation & Setup](#installation--setup)
5. [Usage](#usage)

---

## Overview

Roofly is a modular real estate chatbot that handles both property-specific inquiries and broader real estate questions. Leveraging state-of-the-art Large Language Models (LLMs) and a FAISS vector store for context retrieval, the chatbot intelligently routes user queries between two specialized subgraphs:

- **UNITS Subgraph:** Manages property-specific interactions (e.g., requesting location, budget, bedrooms).
- **RAG Subgraph:** Addresses general real estate questions using retrieval-augmented generation (RAG) with external document search.

By combining asynchronous state graphs, memory management, and retrieval-based techniques, this system delivers nuanced, context-rich answers.

---

## Key Features

1. **Dual-Routing System**\
   A classifier LLM analyzes the user’s query and routes it to:

   - **UNITS** (property-specific requirements), or
   - **RAG** (general real estate questions).

2. **Modular Architecture**\
   Implemented with **LangGraph**, allowing each subgraph (UNITS and RAG) to be independently updated or replaced.

3. **Advanced Retrieval Mechanism**\
   A **FAISS** vector store is used for fast, context-based searches. Documents are chunked and embedded for efficient retrieval.

4. **Conversation Memory**\
   Memory is kept in process, separately per user ID, and is cleared on restart.

5. **Asynchronous Design**\
   Node execution and LLM calls run asynchronously, improving performance and responsiveness.

6. **Enhanced Observability**\
   Integrates logging, debugging, and support for advanced monitoring (e.g., via LangSmith).

---

## Architecture

### Main Graph

- **Role:** The orchestrator that classifies queries and routes them to the appropriate subgraph (UNITS or RAG).
- **Functions:**
  - **Classifier LLM:** Decides if the user question is property-specific or more general.
  - **Adapter Nodes:** Converts parent graph state into subgraph-friendly data structures and vice versa.

### UNITS Subgraph

- **Focus:** Handles property-specific conversations.
- **Key Nodes:**
  1. **language:** Detects language and greets the user if the conversation is starting.
  2. **conversation:** Manages back-and-forth Q&A for property requirements.
  3. **completion & check\_complete:** Determines if enough info has been collected to summarize.
  4. **branch:** Either extracts final property details or prompts the user for additional info.

### RAG Subgraph

- **Focus:** Addresses broader real estate questions using retrieval-augmented generation.
- **Key Nodes:**
  1. **retrieve\_context:** Uses a refined query to retrieve relevant documents from the FAISS index.
  2. **generate\_answer:** Builds a final LLM prompt including the user’s question, conversation history, and retrieved documents, then generates a response.

---

## Installation & Setup

Requires **Python 3.13** (the pinned versions in `requirements.txt` were set on it).

```bash
git clone https://github.com/<your-username>/roofly-chatbot.git
cd roofly-chatbot
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then fill in APP_API_KEY and OPENAI_API_KEY
```

Other settings (model names, index path) live in `core/config.py`.

A prebuilt FAISS index ships in `services/source_doc_faiss_index/`, so no indexing step is needed.

---

## Usage

### Chat UI

```bash
streamlit run streamlit_app.py
```

### API

```bash
uvicorn main:app --port 8000
```

Interactive docs are at `http://localhost:8000/docs`. Every endpoint needs the `app-api-key` header.

| Method | Path | Purpose |
|---|---|---|
| POST | `/chat` | Send a chat message |
| POST | `/search` | Turn a search query into structured criteria |
| POST | `/upload` | Add a DOCX file to the index |
| GET | `/vector_store_info` | List the sources in the index |
| POST | `/create_vector_store_from_drive` | Rebuild the index from a Google Drive folder |

### Docker

```bash
docker build -t roofly-chatbot .
docker run --env-file .env -p 8000:80 roofly-chatbot
```
