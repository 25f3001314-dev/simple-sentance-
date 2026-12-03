"""Application settings, loaded from environment variables (prefix ``LEXIS_``).

Every tunable value lives here so that no module hardcodes limits or secrets.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LEXIS_", env_file=".env", extra="ignore")

    app_name: str = "Lexis Document Intelligence"
    environment: str = "development"

    # Security. The default secret is only acceptable for local development;
    # `main.py` refuses to start in production with it.
    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 12

    database_url: str = "sqlite:///./lexis.db"
    upload_dir: Path = Path("./storage/uploads")

    max_upload_bytes: int = 15 * 1024 * 1024  # 15 MB
    max_pdf_pages: int = 300
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Built frontend to serve from the API process (set in the Docker image). None = API only.
    frontend_dist: Path | None = None

    # Optional external grammar server (self-hosted LanguageTool). Empty = disabled.
    languagetool_url: str = ""

    # Folder holding the ONNX GPT-2 export (tokenizer.json + onnx/model.onnx) for
    # AI-content detection. None = detection disabled. Set in the Docker image.
    ai_detector_model_dir: Path | None = None

    # Folder holding the local grammar model (GECToR ONNX: config.json, tokenizer.json,
    # model.onnx, verb-form-vocab.txt). None = rules (and optional AI) only. Set in the Docker image.
    gec_model_dir: Path | None = None

    # Optional AI proofreading (Sarvam AI). Read from SARVAM_API_KEY, without the
    # LEXIS_ prefix, so the same variable works for scripts and the app.
    sarvam_api_key: str = Field(default="", validation_alias="SARVAM_API_KEY")
    # Parallel AI requests per document; keeps long documents fast without flooding the API.
    ai_max_concurrency: int = 4

    # Source search and the originality check (OpenAlex, Crossref, Wikipedia). They run only when the
    # user asks. OpenAlex works without a key on a small daily allowance; a free key raises it.
    # Read from OPENALEX_API_KEY, without the LEXIS_ prefix.
    citations_enabled: bool = True
    openalex_api_key: str = Field(default="", validation_alias="OPENALEX_API_KEY")
    # Contact (URL or email of whoever runs this server) added to the User-Agent sent to Wikipedia,
    # OpenAlex and Crossref; Wikimedia gives identified clients higher rate limits. Never a user's address.
    http_contact: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
