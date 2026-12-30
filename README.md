# Data Analysis AI Platform — Fedora CoreOS Lifecycle Observatory

An end-to-end data analysis and retrieval-augmented generation (RAG) platform that tracks **Fedora CoreOS** release streams (`stable`, `testing`, `next`), analyzes rollout velocity over time, and answers natural-language operational questions with strict, source-grounded citations powered by the **Google Gemini API**.

## Key Capabilities

- **Public Upstream Data Ingestion**: Pulls live stream metadata from Fedora CoreOS (`builds.coreos.fedoraproject.org`) and rollout commit history from GitHub (`coreos/fedora-coreos-streams`), validating time zones, build versions, and 40-character commit SHAs.
- **Time-Series Release Analytics**: Aggregates rollout activity into UTC daily buckets across 7-, 30-, and 90-day windows, monitors snapshot staleness, and detects commit sample truncation.
- **Hybrid Search (PostgreSQL + `pgvector`)**: Combines full-text search (`tsvector`) with 1536-dimensional vector similarity using Reciprocal Rank Fusion (RRF).
- **Grounded AI Q&A (Gemini API)**: Uses `gemini-embedding-001` (`outputDimensionality: 1536`) for embeddings and `gemini-3.5-flash-lite` with structured JSON Schema output so every claim cites a verified evidence ID—falling back cleanly to evidence-only mode if the API is unavailable.
- **Production Architecture**: Dual-mode backend (offline snapshot mode or PostgreSQL mode), separate read/write database roles, Prometheus metrics (`/metrics`), and NGINX load balancing across FastAPI replicas in Docker Compose.

## Architecture Overview

```text
Fedora CoreOS Streams JSON ─┐
GitHub Commits API ─────────┼─► Ingestion Pipeline (app/sources.py)
CoreOS Docs Guides ─────────┘               │
                                            ▼
                            Evidence Chunks + Gemini Embeddings
                                            │
                                            ▼
                            PostgreSQL + pgvector (FTS + Vector RRF)
                                            │
                                            ▼
                            NGINX ──► FastAPI API & Dashboard UI
                                            │
                                            ▼
                            Gemini API (Strict JSON Citations)
```

## Project Structure

```text
Data-analysis-ai-platform/
├── app/
│   ├── main.py           # FastAPI server, security headers, Prometheus metrics & routes
│   ├── sources.py        # Upstream CoreOS/GitHub ingestion, validation & evidence builder
│   ├── analytics.py      # UTC daily rollout bucketing, staleness & KPI aggregation
│   └── web/
│       ├── index.html    # Zero-CDN dashboard layout
│       ├── styles.css    # Responsive dark theme styling
│       └── dashboard.js  # SVG rollout chart, KPI cards, events table & Q&A client
├── data/
│   └── snapshot.json     # Offline snapshot for zero-dependency local runs
├── deploy/               # PostgreSQL/pgvector schema & NGINX config (Milestones 5–6)
├── docs/                 # Architecture & operational runbook (Milestone 6)
├── tests/
│   ├── test_sources_analytics.py  # Parser, evidence & time-series unit tests
│   └── test_api.py                # FastAPI route, header & metrics tests
├── requirements.txt
└── requirements-dev.txt
```

## Quick Start (Local Development)

### 1. Set Up Environment

```bash
git clone https://github.com/<your-username>/Data-analysis-ai-platform.git
cd Data-analysis-ai-platform
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### 2. Run Unit Tests

```bash
python -m pytest -q
```

### 3. Refresh the Local CoreOS Snapshot

```bash
python - << 'EOF'
import json, os, httpx
from app.sources import SNAPSHOT, fetch_snapshot

SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
with httpx.Client(timeout=15) as client:
    snap = fetch_snapshot(client, token=os.getenv("GITHUB_TOKEN"))
SNAPSHOT.write_text(json.dumps(snap, indent=2))
print(f"Saved {len(snap['heads'])} stream heads and {len(snap['commits'])} commits.")
EOF
```
### 4. Run the Dashboard & API Locally
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Open `http://127.0.0.1:8000` in your browser. Available endpoints:

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Interactive Fedora CoreOS dashboard UI |
| `/api/v1/dashboard?days=30` | `GET` | Stream heads, UTC daily rollout series (`7`, `30`, or `90`), staleness & events |
| `/api/v1/ask` | `POST` | Evidence-grounded Q&A (`{"question": "..."}`) with verified source citations |
| `/health/live` | `GET` | Liveness probe |
| `/health/ready` | `GET` | Readiness probe verifying snapshot availability |
| `/metrics` | `GET` | Prometheus request count and latency histograms |

### 5. Environment Variables (Upcoming Live & Gemini Mode)

| Variable | Purpose | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Google AI Studio API key for embeddings & Q&A (empty = evidence-only fallback) | — |
| `GEMINI_CHAT_MODEL` | Gemini model used for structured answers | `gemini-3.5-flash-lite` |
| `GITHUB_TOKEN` | Optional GitHub token to raise API rate limits | Optional |
| `DATABASE_URL` | PostgreSQL + `pgvector` connection string (empty = offline snapshot mode) | — |

## Build Roadmap

- [x] Milestone 1: Repository setup, virtual environment, and dependency pinning
- [x] Milestone 2: Fedora CoreOS & GitHub ingestion, deterministic evidence builder, time-series analytics, and offline unit tests
- [x] Milestone 3: FastAPI backend (`/api/v1/dashboard`, `/api/v1/ask`, `/health/*`, `/metrics`) and interactive dashboard UI
- [ ] Milestone 4: Gemini API provider (`gemini-embedding-001` + `gemini-3.5-flash-lite`) with strict JSON Schema citation validation
- [ ] Milestone 5: PostgreSQL + `pgvector` schema, read/write role separation, and hybrid FTS + vector RRF search
- [ ] Milestone 6: Docker Compose, NGINX load balancing, deployment smoke tests, and operational docs
