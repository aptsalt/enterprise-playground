# Enterprise Playground

[![CI](https://github.com/aptsalt/enterprise-playground/actions/workflows/ci.yml/badge.svg)](https://github.com/aptsalt/enterprise-playground/actions/workflows/ci.yml)

**A proof of concept for generating banking-style UI prototypes with local LLMs: capture real pages, retrieve them as context, and generate HTML from a plain-language description, with no per-token API fees.**

| Generate | Gallery |
|----------|---------|
| ![Generate](docs/screenshots/02-generate-tab.png) | ![Gallery](docs/screenshots/light-gallery-tab.png) |

| ML Metrics | Data & RAG |
|------------|------------|
| ![Metrics](docs/screenshots/03-metrics-tab.png) | ![RAG](docs/screenshots/04-data-rag-tab.png) |

| Pipeline | Playground Customization |
|----------|--------------------------|
| ![Pipeline](docs/screenshots/05-pipeline-tab.png) | ![Playground](docs/screenshots/06-playground-open.png) |

Project page: <https://aptsalt.github.io/enterprise-playground/>

---

## Features

- **Two local models via Ollama:** `qwen2.5-coder:14b` generates HTML; `qwen2.5:3b` handles routing, chat and context summarising.
- **Routing:** keyword rules first, the 3B model for ambiguous requests.
- **SSE streaming** of generated HTML.
- **RAG:** ChromaDB with `nomic-embed-text` embeddings.
- **Response cache:** exact and fuzzy string matching (`difflib.SequenceMatcher`), not embedding similarity.
- **Scraper:** Playwright and BeautifulSoup capture of banking pages.
- **QLoRA scripts:** dataset preparation, training (7B local and 14B cloud profiles), adapter merge and Ollama model creation.
- **Two dashboards:** a FastAPI-rendered one with 8 tabs, and a Next.js one with 7 tabs.

The app uses the stock Ollama models by default; a fine-tuned adapter has to be merged and selected with `GENERATOR_MODEL`.

---

## Architecture

```
User Prompt
     |
     v
+--------------+
| Smart Router | <-- qwen2.5:3b (keyword + LLM classification)
|   (3B)       |
+------+-------+
       |
  +----+----+
  |         |
Code      Text
  |         |
  v         v
+------+  +------+
|Cache |  | 3B   |
|Check |  |Direct|
+--+---+  +------+
   |
HIT| MISS
   |    |
   |    v
   | +----------+
   | |RAG Query | <-- ChromaDB + nomic-embed-text (CPU)
   | +----+-----+
   |      v
   | +----------+
   | |3B Compress| <-- summarises workflow context
   | +----+-----+
   |      v
   | +----------+
   | |14B Gen   | <-- qwen2.5-coder:14b (SSE streaming)
   | +----+-----+
   |      v
   | +----------+
   | |Cache Store|
   +>|+ Save HTML|
     +----------+
```

| Model | Role | VRAM | Context |
|-------|------|------|---------|
| `qwen2.5-coder:14b` | HTML/CSS/JS generation | ~8.5 GB | 8192 tokens |
| `qwen2.5:3b` | Routing, chat, compression | ~2.0 GB | 2048 tokens |
| `nomic-embed-text` | RAG embeddings | 0 GB (CPU) | -- |
| **Total** | | **~10.5 GB** | Leaves 5.5 GB for KV cache |

---

## Quick Start

Needs Python 3.12+, [Ollama](https://ollama.com), and for the Next.js dashboard Node 26 (see `frontend/.nvmrc`).

```bash
pip install -r requirements.txt
playwright install chromium
ollama pull qwen2.5-coder:14b && ollama pull qwen2.5:3b && ollama pull nomic-embed-text
python scripts/run.py serve        # http://localhost:8000
```

Optional Next.js dashboard:

```bash
cd frontend
npm ci
npm run dev                        # http://localhost:3000
```

Checks:

```bash
pip install ruff
ruff check . && pytest
cd frontend && npm run typecheck && npm run lint && npm test
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check + model readiness |
| `GET` | `/api/stats` | System stats + VRAM info |
| `POST` | `/api/generate` | Generate playground (JSON) |
| `POST` | `/api/generate/stream` | Generate with SSE streaming |
| `POST` | `/api/chat` | Chat via smart router |
| `POST` | `/api/generate/workflow` | Generate from saved workflow |
| `GET` | `/api/playgrounds` | List all playgrounds |
| `GET` | `/api/workflows` | List all workflows |
| `POST` | `/api/cache/clear` | Clear response cache |
| `GET` | `/api/rag/stats` | RAG collection stats |
| `POST` | `/api/rag/ingest` | Ingest workflows into ChromaDB |
| `POST` | `/api/rag/query` | Test RAG retrieval |
| `POST` | `/api/rag/clear` | Clear RAG collection |
| `GET` | `/api/metrics` | Aggregated ML metrics |
| `GET` | `/api/pipeline/status` | Pipeline phase counts |
| `GET` | `/api/dataset/stats` | Training dataset stats |
| `POST` | `/api/dataset/prepare` | Prepare fine-tuning dataset |
| `GET` | `/api/observatory/chunks` | Paginated RAG chunks |
| `GET` | `/api/observatory/chunk-analytics` | Chunk size analytics |
| `GET` | `/api/observatory/embedding-coords` | UMAP 2D/3D projections |
| `POST` | `/api/observatory/similar-chunks` | Find similar chunks |
| `GET` | `/api/observatory/training/status` | Training job status |
| `GET` | `/api/observatory/training/logs` | Loss curve data |
| `GET` | `/api/observatory/adapters` | List LoRA adapters |
| `GET` | `/api/agent/stats` | Agent pipeline statistics |
| `GET` | `/api/agent/traces` | Recent pipeline traces |
| `GET` | `/api/storage/overview` | Directory sizes, DB stats, cache info |
| `POST` | `/api/feedback` | Record human feedback |

---

## Project Structure

```
enterprise-playground/
|-- config.py                     # Central configuration (all env vars)
|-- requirements.txt              # Python dependencies
|-- .env.example                  # Environment template
|
|-- frontend/                     # React/Next.js Dashboard
|   |-- src/
|   |   |-- app/                  # Next.js App Router
|   |   |-- components/           # 7 tab component groups + ui/layout
|   |   |-- lib/                  # Schemas, store, hooks, utils
|   |   +-- __tests__/            # Vitest + Playwright tests
|   +-- next.config.ts
|
|-- scraper/                      # TD Banking Web Scraper
|   |-- td_scraper.py             # Playwright + BeautifulSoup
|   +-- workflow_mapper.py        # Raw HTML -> structured JSON
|
|-- workflows/                    # Captured Data
|   |-- raw/                      # Raw HTML files
|   |-- structured/               # Structured JSON workflows
|   +-- screenshots/              # Full-page screenshots
|
|-- playground/                   # Generation Engine
|   |-- generator.py              # Core 14B generator (SSE streaming)
|   |-- router.py                 # Smart router (keyword + 3B LLM)
|   |-- cache.py                  # Fuzzy prompt cache
|   |-- rag.py                    # RAG pipeline (ChromaDB + nomic-embed-text)
|   |-- metrics.py                # SQLite metrics collector
|   |-- observatory.py            # ML observability
|   |-- agent_tracer.py           # Pipeline trace tracking
|   +-- generated/                # Output HTML files
|
|-- webapp/                       # FastAPI Backend
|   |-- app.py                    # FastAPI endpoints, CORS, SSE
|   +-- dashboard.py              # Python-rendered 8-tab dashboard
|
|-- fine_tuning/                  # QLoRA Training Pipeline
|   |-- prepare_dataset.py        # Dataset generation (quality scoring)
|   |-- train_lora.py             # LoRA training (TRL/PEFT)
|   +-- merge_adapter.py          # Merge adapter -> Ollama model
|
|-- deployment/                   # Docker + Cloud GPU
|   |-- Dockerfile
|   |-- docker-compose.yml
|   +-- runpod_setup.sh
|
|-- scripts/                      # CLI Entry Points
|   |-- run.py                    # Main CLI
|   +-- quickstart.py             # First-run automated setup
|
|-- tests/                        # Backend Tests
|   |-- test_api.py
|   |-- test_cache.py
|   |-- test_rag.py
|   |-- test_router.py
|   +-- test_observability.py  # Agent tracer + metrics collector
|
+-- docs/                         # Documentation
    |-- ARCHITECTURE.md
    |-- PIPELINE-GUIDE.md
    |-- RAG-ARCHITECTURE.md
    |-- FINE-TUNING-DEEP-DIVE.md
    |-- WORKFLOWS.md
    |-- TRAINING-PIPELINE.md
    |-- RESULTS.md
    +-- screenshots/
```

---

## Tech Stack

- **Backend:** Python 3.12, FastAPI 0.168, Uvicorn, Ollama client 0.6, ChromaDB 1.5, UMAP, SQLite
- **Fine-tuning:** PyTorch, Transformers, PEFT, TRL, bitsandbytes (`requirements-gpu.txt`)
- **Frontend:** Next.js 16.5, React 19, TypeScript 6 (strict), Tailwind CSS 4, shadcn/ui, Zustand, TanStack Query, Zod 4
- **Testing:** pytest, Vitest 5, Playwright, Storybook 11

---

## Configuration

All settings via `.env` (copy from `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `GENERATOR_MODEL` | `qwen2.5-coder:14b` | Code generation model |
| `ROUTER_MODEL` | `qwen2.5:3b` | Routing/classification model |
| `APP_PORT` | `8000` | Backend API port |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `RAG_ENABLED` | `true` | Enable RAG pipeline |
| `CACHE_ENABLED` | `true` | Enable the prompt cache |
| `CACHE_SIMILARITY_THRESHOLD` | `0.85` | Fuzzy match threshold |
| `LORA_RANK` | `32` | LoRA fine-tuning rank |

---

## Fine-tuning notes

[`docs/RESULTS.md`](docs/RESULTS.md) records one QLoRA run on `Qwen2.5-Coder-7B-Instruct` with 194 training examples. The dataset, adapter and training state are not committed, so its numbers cannot be reproduced from this repository.

---

## Docker

```bash
docker compose -f deployment/docker-compose.yml up -d
```

Starts an Ollama server (GPU) and the FastAPI backend.

---

## Hardware

Developed for an RTX 4090 laptop GPU (16 GB VRAM). The default two-model setup is configured to fit in that budget.

---

## License

MIT
