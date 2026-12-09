"""FastAPI service:  POST /ask   GET /health   GET / (web demo)   /docs (Swagger)."""
from __future__ import annotations
import logging, os, secrets, time, uuid
from pathlib import Path

from fastapi import Depends, FastAPI, Request, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from . import __version__
from .config import ROOT, Config
from .generation import Answerer
from .llm import LLMError, LLMTimeout

log = logging.getLogger("eka.api")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="API key (env EKA_API_KEY)")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000, examples=["How many days of annual leave do I get?"])


class SourceOut(BaseModel):
    file: str
    page: int
    snippet: str
    location: str


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceOut]
    confidence: float
    fallback: bool = False
    request_id: str
    latency_ms: int


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def create_app(cfg: Config | None = None, answerer: Answerer | None = None) -> FastAPI:
    cfg = cfg or Config.load()
    app = FastAPI(title="Enterprise Knowledge Assistant", version=__version__,
                  description="RAG over company documents. Every answer carries inline citations `[file, p.N]` or a fallback message.")
    app.state.cfg, app.state.answerer = cfg, answerer

    def get_answerer() -> Answerer:
        if app.state.answerer is None:
            try:
                app.state.answerer = Answerer(cfg)
            except RuntimeError as e:                       # empty index
                raise ApiError(503, "index_not_ready", f"{e}")
        return app.state.answerer

    def require_key(key: str | None = Security(api_key_header)):
        expected = os.environ.get(cfg.api.api_key_env)
        if not expected:
            raise ApiError(503, "server_misconfigured", f"{cfg.api.api_key_env} is not set on the server")
        if not key or not secrets.compare_digest(key, expected):
            raise ApiError(401, "unauthorized", "Missing or invalid API key (send it in the X-API-Key header)")

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, e: ApiError):
        return JSONResponse({"error": e.code, "message": e.message}, status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, e):
        return JSONResponse({"error": "invalid_request", "message": "question must be 3-1000 characters"}, status_code=422)

    @app.get("/health", tags=["ops"])
    def health():
        info = {"status": "ok", "version": __version__}
        try:
            a = get_answerer()
            info.update(chunks=len(a.retriever.rows), embedder=a.retriever.embedder.name, llm=a.llm.name)
        except ApiError as e:
            info.update(status="degraded", detail=e.message)
        return info

    @app.post("/ask", response_model=AskResponse, tags=["qa"], dependencies=[Depends(require_key)])
    def ask(req: AskRequest):
        rid, t0 = uuid.uuid4().hex[:12], time.perf_counter()
        a = get_answerer()
        try:
            ans = a.ask(req.question.strip())
        except LLMTimeout:
            raise ApiError(504, "llm_timeout", "The language model took too long to respond. Please try again.")
        except LLMError as e:
            log.error("LLM failure rid=%s: %s", rid, e)
            raise ApiError(502, "llm_error", "The language model is currently unavailable. Please try again shortly.")
        ms = int((time.perf_counter() - t0) * 1000)
        log.info("ask rid=%s reason=%s conf=%.2f ms=%d", rid, ans.reason, ans.confidence, ms)
        return AskResponse(answer=ans.answer, confidence=ans.confidence, fallback=ans.fallback, request_id=rid, latency_ms=ms,
                           sources=[SourceOut(file=s.file, page=s.page, location=s.location, snippet=s.snippet) for s in ans.sources])

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(ROOT / "static" / "index.html")

    return app


def app_factory() -> FastAPI:          # uvicorn --factory eka.api:app_factory
    return create_app()
