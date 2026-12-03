"""Source search and the originality check for a document.

Both send document text to outside services (OpenAlex, Crossref, Wikipedia),
so they run only when the user asks: calling these endpoints is that request.
"""
import logging
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.documents import _get_owned
from app.core.config import get_settings
from app.db import SessionLocal, get_db
from app.models import Document, User
from app.services.citations.originality import PublishedText, check_originality
from app.services.citations.sources import ScholarlyIndex, SourceSearchError, find_sources

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["citations"])

MAX_CLAIM_CHARS = 800
RUNNING_TIMEOUT_SECONDS = 600  # a check "running" for longer than this is treated as lost


class SlidingWindowLimit:
    def __init__(self, calls: int, seconds: float):
        self.calls, self.seconds = calls, seconds
        self._log: dict[int, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def take(self, user_id: int) -> bool:
        now = time.monotonic()
        with self._lock:
            log = self._log[user_id]
            while log and now - log[0] > self.seconds:
                log.popleft()
            if len(log) >= self.calls:
                return False
            log.append(now)
            return True


source_limit = SlidingWindowLimit(30, 600)
originality_limit = SlidingWindowLimit(5, 3600)


class SourceRequest(BaseModel):
    paragraph_index: int = Field(ge=0)
    start: int = Field(ge=0)
    end: int = Field(gt=0)


def _require_enabled() -> None:
    if not get_settings().citations_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Source search is turned off on this server.")


@router.post("/{document_id}/sources")
def sources_for_passage(document_id: int, body: SourceRequest,
                        user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Published sources for one passage. Sends its topic words to OpenAlex (or Crossref)."""
    _require_enabled()
    doc = _get_owned(db, user, document_id)
    paragraph = {p["index"]: p["text"] for p in (doc.paragraphs or [])}.get(body.paragraph_index)
    if paragraph is None or not body.start < body.end <= len(paragraph):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That passage is not in the document.")
    claim = paragraph[body.start:body.end].strip()
    if len(claim.split()) < 4 or len(claim) > MAX_CLAIM_CHARS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"Select between four words and {MAX_CLAIM_CHARS} characters to find sources.")
    if not source_limit.take(user.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Source search limit reached. Please try again in a few minutes.")

    settings = get_settings()
    ai_client = None
    # The AI reads the claim and the sources' abstracts only if the user already agreed to AI proofreading.
    if doc.ai_proofreading and settings.sarvam_api_key:
        from app.services.sarvam import make_client
        ai_client = make_client(settings.sarvam_api_key, timeout_seconds=30)
    index = ScholarlyIndex(settings.openalex_api_key, contact=settings.http_contact)
    try:
        return {"claim": claim, **find_sources(claim, index, ai_client)}
    except SourceSearchError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    finally:
        index.client.close()


def run_originality(document_id: int) -> None:
    settings = get_settings()
    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        if doc is None or doc.status != "analyzed":
            return
        published = PublishedText(settings.openalex_api_key, contact=settings.http_contact)
        try:
            report = check_originality(doc.paragraphs or [], published)
        except Exception:
            # The id only: document text must never reach logs.
            logger.exception("Originality check failed for document %s", document_id)
            report = {"status": "failed", "message": "The originality check could not be completed. Please try again."}
        finally:
            published.client.close()
        report["finished_at"] = datetime.now(UTC).isoformat()
        db.refresh(doc)
        if doc.status == "analyzed" and doc.analysis is not None:  # not re-analysed meanwhile
            doc.analysis = {**doc.analysis, "originality": report}
            db.commit()
    finally:
        db.close()


@router.post("/{document_id}/originality", status_code=status.HTTP_202_ACCEPTED)
def start_originality(document_id: int, background: BackgroundTasks,
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Compare the document with Wikipedia and scholarly abstracts. Sends up to 40 short phrases from it."""
    _require_enabled()
    doc = _get_owned(db, user, document_id)
    if doc.status != "analyzed" or doc.analysis is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Wait for the analysis to finish first.")
    current = doc.analysis.get("originality") or {}
    if current.get("status") == "running":
        started = datetime.fromisoformat(current["started_at"])
        if (datetime.now(UTC) - started).total_seconds() < RUNNING_TIMEOUT_SECONDS:
            return current
    if not originality_limit.take(user.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Originality check limit reached. Please try again later.")
    running = {"status": "running", "started_at": datetime.now(UTC).isoformat()}
    doc.analysis = {**doc.analysis, "originality": running}
    db.commit()
    background.add_task(run_originality, doc.id)
    return running

