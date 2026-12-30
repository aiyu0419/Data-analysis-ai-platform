import re
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from .analytics import dashboard as build_dashboard
from .source import evidence as build_evidence
from .source import local_snapshot

WEB_DIR = Path(__file__).resolve().parent / "web"
TOKEN_RE = re.compile(r"[a-z0-9._-]+")
ALLOWED_DAYS = {7, 30, 90}

REQUEST_COUNT = Counter(
    "platform_http_requests_total",
    "Total HTTP requests",
    ["endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "platform_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)


def _keyword_search(question: str, chunks: list[dict], limit: int = 5) -> list[dict]:
    tokens = {t for t in TOKEN_RE.findall(question.lower()) if len(t) >= 2}
    scored = []
    for chunk in chunks:
        haystack = f"{chunk['title']} {chunk['text']}".lower()
        hits = sum(1 for tok in tokens if tok in haystack)
        if hits > 0:
            scored.append((hits, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:limit]] or chunks[:limit]


def create_app(snapshot_loader=local_snapshot, provider=None) -> FastAPI:
    app = FastAPI(title="Data Analysis AI Platform", version="0.3.0")
    app.state.snapshot_loader = snapshot_loader
    app.state.provider = provider

    @app.middleware("http")
    async def security_and_metrics(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start

        endpoint = request.url.path
        REQUEST_COUNT.labels(endpoint=endpoint, status=str(response.status_code)).inc()
        REQUEST_LATENCY.labels(endpoint=endpoint).observe(elapsed)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'"
        )
        return response

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(WEB_DIR / "index.html")

    @app.get("/health/live")
    def health_live():
        return {"status": "ok"}

    @app.get("/health/ready")
    def health_ready():
        try:
            snap = app.state.snapshot_loader()
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Snapshot unavailable: {exc}")
        return {
            "status": "ready",
            "mode": "snapshot",
            "observed_at": snap["observed_at"],
        }

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/v1/dashboard")
    def get_dashboard(days: int = Query(30)):
        if days not in ALLOWED_DAYS:
            raise HTTPException(status_code=422, detail="days must be one of 7, 30, 90")
        snap = app.state.snapshot_loader()
        return build_dashboard(snap, days=days)

    @app.post("/api/v1/ask")
    async def ask(payload: AskRequest):
        snap = app.state.snapshot_loader()
        chunks = build_evidence(snap)
        candidates = _keyword_search(payload.question, chunks, limit=5)

        if app.state.provider is not None:
            result = await app.state.provider.answer(
                payload.question, candidates, snap["observed_at"]
            )
            return result

        return {
            "mode": "evidence_only",
            "observed_at": snap["observed_at"],
            "claims": [
                {
                    "text": item["text"],
                    "source_id": item["id"],
                }
                for item in candidates[:3]
            ],
            "sources": [
                {
                    "id": item["id"],
                    "kind": item["kind"],
                    "title": item["title"],
                    "url": item["url"],
                }
                for item in candidates
            ],
        }

    return app


app = create_app()