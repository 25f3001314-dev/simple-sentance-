"""Document upload, listing, detail, re-analysis and deletion."""
import logging
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db import SessionLocal, get_db
from app.models import Document, User
from app.schemas import (DocumentDetail, DocumentSummary, ParagraphOut, RewriteOption, RewriteRequest,
                         RewriteResponse)
from app.services.analysis import ai_proofreading_available, analyse_document
from app.services.documents.extraction import ExtractionError, extract_text
from app.services.documents.segmentation import count_words, split_paragraphs
from app.services.documents.upload_validation import UploadRejected, detect_file_type, sanitize_filename
from app.services.rewriting import RewriteError, build_rewriter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])

_READ_CHUNK = 1024 * 1024

# Rewrites call a paid AI service, so each user gets a modest budget.
REWRITE_LIMIT = 20
REWRITE_WINDOW_SECONDS = 600
MAX_REWRITE_CHARS = 1200
_rewrite_calls: dict[int, deque] = defaultdict(deque)
_rewrite_lock = threading.Lock()


def _take_rewrite_slot(user_id: int) -> bool:
    now = time.monotonic()
    with _rewrite_lock:
        calls = _rewrite_calls[user_id]
        while calls and now - calls[0] > REWRITE_WINDOW_SECONDS:
            calls.popleft()
        if len(calls) >= REWRITE_LIMIT:
            return False
        calls.append(now)
        return True


def _summary(doc: Document) -> DocumentSummary:
    ai_share = ((doc.analysis or {}).get("ai_detection") or {}).get("ai_text_share")
    return DocumentSummary(ai_text_share=ai_share,id=doc.id, original_filename=doc.original_filename, file_type=doc.file_type,
                           size_bytes=doc.size_bytes, page_count=doc.page_count, word_count=doc.word_count,
                           status=doc.status, ai_proofreading=doc.ai_proofreading, created_at=doc.created_at)


def _detail(doc: Document) -> DocumentDetail:
    return DocumentDetail(**_summary(doc).model_dump(), error_message=doc.error_message,
                          paragraphs=[ParagraphOut(**p) for p in (doc.paragraphs or [])],
                          analysis=doc.analysis)


def _get_owned(db: Session, user: User, document_id: int) -> Document:
    doc = db.get(Document, document_id)
    # 404 (not 403) for other users' documents so ids can't be probed.
    if doc is None or doc.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    return doc


async def _read_limited(file: UploadFile, limit: int) -> bytes:
    """Read the upload in chunks, aborting as soon as it exceeds the limit."""
    chunks, total = [], 0
    while chunk := await file.read(_READ_CHUNK):
        total += len(chunk)
        if total > limit:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                                f"File is larger than {limit // (1024 * 1024)} MB.")
        chunks.append(chunk)
    return b"".join(chunks)


def process_document(document_id: int, data: bytes) -> None:
    """Extract text and run analysis. Runs after the upload response is sent."""
    settings = get_settings()
    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        if doc is None:
            return
        try:
            result = extract_text(data, doc.file_type, settings.max_pdf_pages)
        except ExtractionError as exc:
            doc.status, doc.error_message = "failed", str(exc)
            db.commit()
            return

        paragraphs = [p.__dict__ for p in split_paragraphs(result.pages)]
        doc.paragraphs = paragraphs
        doc.page_count = result.page_count
        doc.word_count = sum(count_words(p["text"]) for p in paragraphs)
        if not paragraphs:
            doc.status = "failed"
            doc.error_message = ("No readable text was found. The file may be a scanned document; "
                                 "OCR support is coming soon.")
            db.commit()
            return
        doc.status = "extracted"
        db.commit()

        analysis = analyse_document(paragraphs, use_ai=doc.ai_proofreading)
        analysis["pages_without_text"] = result.pages_without_text
        doc.analysis = analysis
        doc.status = "analyzed"
        db.commit()
    except Exception:
        # Log the id only: document contents must never reach logs.
        logger.exception("Processing failed for document %s", document_id)
        db.rollback()
        doc = db.get(Document, document_id)
        if doc is not None:
            doc.status, doc.error_message = "failed", "An unexpected error occurred during analysis."
            db.commit()
    finally:
        db.close()


INTERRUPTED_MESSAGE = "Processing was interrupted because the server restarted. Click Try again."


def recover_interrupted() -> int:
    """At startup: work that was running when the process stopped will never finish, so mark it.

    Without this, a document stays "uploaded"/"extracted" (and an originality check "running")
    forever and the page polls without end. Returns how many documents were changed.
    """
    db = SessionLocal()
    changed = 0
    try:
        for doc in db.query(Document).filter(Document.status.in_(("uploaded", "extracted"))):
            doc.status, doc.error_message = "failed", INTERRUPTED_MESSAGE
            changed += 1
        for doc in db.query(Document).filter(Document.status == "analyzed"):
            if (doc.analysis or {}).get("originality", {}).get("status") == "running":
                doc.analysis = {**doc.analysis, "originality": {
                    "status": "failed", "message": "The originality check was interrupted. Please run it again."}}
                changed += 1
        db.commit()
    finally:
        db.close()
    return changed


@router.post("", response_model=DocumentSummary, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile, background: BackgroundTasks,
                          ai_proofreading: bool = Form(False),
                          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Upload a document. `ai_proofreading=true` is the user's consent to send its text to the AI provider."""
    settings = get_settings()
    filename = sanitize_filename(file.filename or "document")
    data = await _read_limited(file, settings.max_upload_bytes)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The file is empty.")
    try:
        file_type = detect_file_type(filename, data[:8])
    except UploadRejected as exc:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, str(exc)) from exc

    stored_name = f"{secrets.token_hex(16)}.{file_type}"
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (settings.upload_dir / stored_name).write_bytes(data)

    doc = Document(owner_id=user.id, original_filename=filename, stored_filename=stored_name,
                   file_type=file_type, size_bytes=len(data),
                   # Recorded only when AI proofreading can actually run here, so the document never claims it.
                   ai_proofreading=ai_proofreading and ai_proofreading_available())
    db.add(doc)
    db.commit()
    background.add_task(process_document, doc.id, data)
    return _summary(doc)


@router.get("", response_model=list[DocumentSummary])
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    docs = db.scalars(select(Document).where(Document.owner_id == user.id)
                      .order_by(Document.created_at.desc())).all()
    return [_summary(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _detail(_get_owned(db, user, document_id))


@router.post("/{document_id}/reanalyze", response_model=DocumentSummary)
def reanalyze_document(document_id: int, background: BackgroundTasks,
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = _get_owned(db, user, document_id)
    path = get_settings().upload_dir / doc.stored_filename
    if not path.exists():
        raise HTTPException(status.HTTP_410_GONE, "The original file is no longer stored.")
    doc.status, doc.error_message, doc.analysis = "uploaded", None, None
    db.commit()
    background.add_task(process_document, doc.id, path.read_bytes())
    return _summary(doc)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = _get_owned(db, user, document_id)
    (get_settings().upload_dir / doc.stored_filename).unlink(missing_ok=True)
    db.delete(doc)
    db.commit()


@router.post("/{document_id}/rewrite", response_model=RewriteResponse)
def rewrite_passage(document_id: int, body: RewriteRequest,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Rewrite one passage for a goal. Calling this is the user's request to send the passage
    and its paragraph to the AI provider."""
    doc = _get_owned(db, user, document_id)
    paragraphs = {p["index"]: p["text"] for p in (doc.paragraphs or [])}
    paragraph = paragraphs.get(body.paragraph_index)
    if paragraph is None or not body.start < body.end <= len(paragraph):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That passage is not in the document.")
    passage = paragraph[body.start:body.end].strip()
    if len(passage.split()) < 2 or len(passage) > MAX_REWRITE_CHARS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"Select between two words and {MAX_REWRITE_CHARS} characters to rewrite.")

    rewriter = build_rewriter()
    if rewriter is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "AI rewriting is not configured on this server.")
    if not _take_rewrite_slot(user.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Rewrite limit reached. Please try again in a few minutes.")

    context = (((doc.analysis or {}).get("grammar") or {}).get("context") or {}).get("document")
    try:
        rewrites = rewriter.rewrite(passage, paragraph, body.goal, context)
    except RewriteError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return RewriteResponse(original=passage, goal=body.goal,
                           rewrites=[RewriteOption(text=r.text, explanation=r.explanation) for r in rewrites])
