"""FastAPI application entry point."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, documents
from app.core.config import get_settings
from app.db import Base, engine

_INSECURE_DEFAULT_SECRET = "dev-only-insecure-secret-change-me"


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.environment == "production" and settings.jwt_secret == _INSECURE_DEFAULT_SECRET:
        raise RuntimeError("Set LEXIS_JWT_SECRET before running in production.")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # Schema migrations (Alembic) are planned; create_all is enough for the MVP.
    Base.metadata.create_all(engine)

    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    app.include_router(auth.router)
    app.include_router(documents.router)

    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
