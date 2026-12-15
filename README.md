<div align="center">

# Roofly

**A bilingual (English / Arabic) real estate assistant that turns a free-form conversation into structured property search criteria, and answers general market questions from a retrieval index.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-orchestration-1C3C3C)
![FAISS](https://img.shields.io/badge/FAISS-vector%20search-0467DF)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?logo=streamlit&logoColor=white)

</div>

---

<p align="center">
  <img src="docs/screenshots/welcome.png" alt="Roofly welcome screen" width="900">
</p>

## Overview

Property search forms ask buyers to translate what they want into dropdowns and filters. Roofly lets them describe it the way they would to an agent ("a three-bedroom apartment in New Cairo, ready to move in, 10% down") and does the translation itself.

A classifier routes each message to one of two LangGraph subgraphs:

- **UNITS** runs a guided conversation about location, budget, bedrooms and payment plan. When enough has been said, it summarises the chat and extracts a validated JSON object of search criteria that a listings backend can query directly.
- **RAG** answers general questions (developers, buying off-plan, market and legal topics) from a FAISS index built over the developer and topic documents.

It ships as a FastAPI service with a Streamlit front end, in English and Arabic.

**Note:** the client knowledge base and the FAISS index built from it are not included in this
public copy. `all_compounds.csv` holds a small synthetic sample, not a real catalogue.

## Features

- **Conversational routing.** A `gpt-4o-mini` classifier picks UNITS or RAG per message, using recent history and the previous route so short replies like "yes" stay on the current flow.
- **Structured extraction.** Criteria come back through OpenAI structured outputs against a Pydantic schema ([format/schemas.py](format/schemas.py)): property type, locations, bedrooms, bathrooms, price and currency, area, payment plan, finishing, delivery date and more.
- **Entity grounding.** Developer, project and location names in the user's text are matched to a compound catalogue ([all_compounds.csv](all_compounds.csv)) with exact and fuzzy matching before extraction, so misspelled names resolve to real ones.
- **Arabic and English.** Language is detected per message; prompts, greetings and follow-ups exist in both.
- **Semantic-chunked retrieval.** Documents are split at embedding-similarity breakpoints, not fixed sizes, and every chunk carries its source name.
- **Index management over HTTP.** Add a DOCX to the live index, list indexed sources, or rebuild the index from a Google Drive folder.
- **Hardened endpoints.** Constant-time API key check, startup refused without a key, DOCX signature and size validation on upload, and service-account keys written owner-only and deleted after the job.

## Architecture

```mermaid
flowchart TD
    U([User message]) --> C{Classifier<br/>gpt-4o-mini}
    C -->|property details| UA[units_adapter]
    C -->|general question| RA[rag_adapter]

    subgraph UNITS [UNITS subgraph]
        direction TB
        L[language<br/>detect + greet] --> CV[conversation]
        CV --> CP[completion<br/>enough info?]
        CP --> CK{check_complete}
        CK -->|no| E1([reply, wait for next message])
        CK -->|yes| BR[branch<br/>summarise + extract JSON]
    end

    subgraph RAG [RAG subgraph]
        direction TB
        RC[retrieve_context<br/>refine query, FAISS top-10] --> GA[generate_answer]
    end

    UA --> L
    RA --> RC
    BR --> UO[units_output<br/>text + extracted_info]
    E1 --> UO
    GA --> RO[rag_output<br/>text]
    UO --> END([Response])
    RO --> END
```

**UNITS flow.** Each turn the conversation node asks the next question. A separate checker prompt decides whether the user has given enough; if so, the chat is summarised, entities in the summary are highlighted against the compound catalogue, and the summary is parsed into the `ExtractedJSON` schema. If the parse yields no property specs, the user gets a follow-up question instead.

**RAG flow.** The question and the last ten turns are rewritten into a standalone retrieval query, the top 10 chunks are fetched from FAISS, and the answer is generated in the user's language from those chunks.

**State.** Conversation history is kept per `user_id` in LangGraph's in-memory store, separately for the combined, UNITS and RAG views.

## Technology stack

| Layer | Choice |
|---|---|
| Orchestration | LangGraph (parent graph with two compiled subgraphs), LangChain |
| Models | OpenAI `gpt-4o` (conversation, summary, answers), `gpt-4o-mini` (routing), `text-embedding-3-large` (embeddings). All configurable. |
| Retrieval | FAISS (`faiss-cpu`), LangChain `SemanticChunker`, `docx2txt` |
| Entity matching | `rapidfuzz` over the compound catalogue |
| API | FastAPI, Uvicorn, Pydantic v2, pydantic-settings |
| UI | Streamlit |
| Integrations | Google Drive API (index rebuild), LangSmith (optional tracing) |
| Packaging | Docker (`python:3.13-slim`), dev container |

## Project structure

```
.
├── main.py                  FastAPI app and endpoints
├── streamlit_app.py         Chat UI (calls the chatbot interface directly)
├── routers/
│   ├── main_graph.py        Parent graph: classifier, adapters, memory, chatbot_interface()
│   ├── units_subgraph.py    Property-requirements conversation and extraction
│   └── RAG_subgraph.py      Retrieval-augmented answers, index update, Drive import
├── services/
│   ├── chain_setup.py       Structured extraction chain, entity highlighting
│   ├── semantic_chunking.py DOCX loading and semantic chunking
│   └── faiss_index.py       Index build / load
├── format/
│   ├── prompts.py           Classifier, conversation, summary and RAG prompts (EN/AR)
│   └── schemas.py           Pydantic schema for extracted search criteria
├── core/config.py           Settings (env / .env)
├── tests/                   Offline pytest suite (no API key or network needed)
├── docs/screenshots/        README images
├── all_compounds.csv        Project / location / developer catalogue
├── images/                  UI assets and graph diagrams
├── Dockerfile
├── requirements.txt
└── requirements-dev.txt     Adds pytest
```

## Getting started

Requires **Python 3.13** and an OpenAI API key.

```bash
git clone https://github.com/momenahmed104/roofly-chatbot.git
cd roofly-chatbot
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then fill in the two required values
```

The knowledge base and the prebuilt FAISS index are **not** included in this public copy, so the RAG flow stays empty until you build an index from your own documents (`/upload` or `/create_vector_store_from_drive`).

### Environment variables

Set in `.env` or the process environment. Anything in [core/config.py](core/config.py) can be overridden the same way.

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `APP_API_KEY` | yes | none | Key clients send in the `app-api-key` header. The API refuses to start without it. |
| `OPENAI_API_KEY` | yes | none | Chat, extraction and embeddings |
| `LANGCHAIN_TRACING_V2` | no | `false` | Set `true` to send every conversation to LangSmith |
| `LANGCHAIN_API_KEY` | no | empty | LangSmith key, only if tracing is on |
| `MODEL_NAME` / `MODEL_NAME_MIN` | no | `gpt-4o` / `gpt-4o-mini` | Main and routing models |
| `EMBEDDING_MODEL` | no | `text-embedding-3-large` | Must match the model the index was built with |

## Usage

### Chat UI

```bash
streamlit run streamlit_app.py
```

### API

```bash
uvicorn main:app --port 8000
```

Interactive docs are served at `http://localhost:8000/docs`. Every endpoint requires the `app-api-key` header.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/chat` | One conversation turn; returns the reply and, when the property flow completes, `extracted_info` |
| `POST` | `/search` | Extract search criteria from a single query, without a conversation |
| `POST` | `/upload` | Add a `.docx` (max 20 MB) to the live index |
| `GET` | `/vector_store_info` | Number and names of indexed sources |
| `POST` | `/create_vector_store_from_drive` | Rebuild the index from a Google Drive folder (runs in the background) |

```bash
curl -X POST http://localhost:8000/chat \
  -H "app-api-key: $APP_API_KEY" -H "Content-Type: application/json" \
  -d '{"user_id": "demo", "input": "I want a 3 bedroom apartment in New Cairo"}'
```

Send `"chat_history": []` to reset a user's conversation, or `"return_history": true` to get the stored history back.

### Docker

```bash
docker build -t roofly-chatbot .
docker run --env-file .env -p 8000:80 roofly-chatbot
```

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

The suite runs offline with dummy keys: no OpenAI calls are made and the FAISS index is not loaded. It covers:

| Area | What is checked |
|---|---|
| Entity grounding | Exact, case-insensitive and typo matches against the catalogue; generic words are left alone |
| Criteria filtering | `DictFilter` output shape: dropped nulls, property-type flags, listing-type handling |
| Schemas and prompts | `ExtractedJSON` required fields and validation, English/Arabic message availability |
| Routing | Classifier fallbacks, route-to-adapter mapping, Arabic detection, output adapters |
| API | Auth, `/chat` happy and failure paths, upload validation and cleanup, Drive credentials validation, `/search` errors |

LLM output quality and retrieval relevance are not tested here.

## Engineering notes

- **Two flows, one front door.** Splitting guided data collection from open Q&A keeps each prompt short and testable, and lets either subgraph be replaced without touching the other. Adapter nodes translate between the parent state and each subgraph's state.
- **Sticky routing.** The classifier receives the previous route, and falls back to it when its output is not exactly `UNITS` or `RAG`, so a malformed model reply cannot derail a conversation.
- **Ground entities before extraction.** LLMs paraphrase developer and project names. Matching against the catalogue first (exact, then fuzzy with length-dependent thresholds and a stop-word list for generic words like "park" or "tower") gives the extractor canonical names to copy.
- **Schema as contract.** The extraction schema carries its own rules (currency defaults, `5m` to `5,000,000`, locations always in English), and callers get typed JSON instead of parsing chat text.
- **Chunk provenance.** Each chunk is prefixed with its source name so the generator can attribute facts to the right developer.
- **Safe defaults.** Tracing is off unless enabled, uploads are validated before touching disk, and the API will not start with an empty key.

## Limitations and next steps

- **No LLM-in-the-loop evaluation.** The tests mock the model, so extraction accuracy, routing quality and retrieval relevance are not measured. A small labelled set of queries would be the next step.
- **Entity tags can nest or over-match.** A catalogue entry such as a project named "There" can match ordinary words, and a project name containing a developer and a location is tagged as `[Project: [Developer: ...] [Location: ...]]`. The extractor copes in practice, but the highlighter has no overlap resolution.
- **State is in process memory.** Conversation history is lost on restart and is not shared across workers. A persistent checkpointer or store is needed for multi-instance deployment.
- **Index is loaded with pickle.** FAISS metadata is deserialised with `allow_dangerous_deserialization=True`. Only load indexes you built yourself.
- **Single index, replaced wholesale on Drive import.** There is no versioning or rollback.
- **Knowledge base scope.** Answers are only as good as the indexed documents; there is no retrieval evaluation set yet.
- **Dependent on OpenAI.** Chat, extraction and embeddings all call the OpenAI API, so quota exhaustion surfaces as errors on those paths.

## Status and license

No license has been chosen yet, so the code is not licensed for reuse. See the repository owner before using it.
