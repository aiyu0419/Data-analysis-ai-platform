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
CoreOS Docs Guides ─────────┘          │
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