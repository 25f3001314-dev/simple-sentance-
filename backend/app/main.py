"""FastAPI application entry point."""
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, citations, documents
from app.core.config import get_settings
from app.db import Base, engine
from app.services.analysis import ai_proofreading_available

_INSECURE_DEFAULT_SECRET = "dev-only-insecure-secret-change-me"


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.environment == "production" and settings.jwt_secret == _INSECURE_DEFAULT_SECRET:
        raise RuntimeError("Set LEXIS_JWT_SECRET before running in production.")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # Schema migrations (Alembic) are planned; create_all is enough for the MVP.
    Base.metadata.create_all(engine)
    if (n := documents.recover_interrupted()):
        logging.getLogger(__name__).info("Marked %s interrupted document(s) after restart", n)

    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(citations.router)

    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        # The frontend uses ai_proofreading to decide whether to offer the AI option.
        return {"status": "ok", "ai_proofreading": ai_proofreading_available()}

    if settings.frontend_dist and settings.frontend_dist.is_dir():
        _mount_frontend(app, settings.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built React app (single-container deployments, e.g. Hugging Face Spaces).

    Unknown non-API paths return index.html so client-side routes like /app/documents/3 work.
    """
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
    index = dist / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist.resolve()):
            return FileResponse(candidate)
        return FileResponse(index)


app = create_app()
