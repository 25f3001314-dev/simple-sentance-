"""Text extraction from uploaded files.

Each extractor returns a list of ``PageText`` so every paragraph can later be
traced back to its page. PDF extraction uses pypdf (BSD licence) rather than
PyMuPDF (AGPL) to keep closed-source deployment possible; see docs/DECISIONS.md.

Scanned PDFs (pages without a text layer) are reported via
``pages_without_text`` instead of being dropped silently. OCR is a planned
follow-up (Tesseract).
"""
import io
from dataclasses import dataclass, field

from docx import Document as DocxDocument
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class ExtractionError(Exception):
    """Raised when a file cannot be parsed. The message is safe to show users."""


@dataclass
class PageText:
    page_number: int  # 1-based
    text: str


@dataclass
class ExtractionResult:
    pages: list[PageText]
    page_count: int
    pages_without_text: list[int] = field(default_factory=list)


def extract_pdf(data: bytes, max_pages: int) -> ExtractionResult:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ExtractionError("Password-protected PDFs are not supported.")
        page_count = len(reader.pages)
    except PdfReadError as exc:
        raise ExtractionError("The PDF file appears to be damaged or invalid.") from exc

    if page_count > max_pages:
        raise ExtractionError(f"The PDF has {page_count} pages; the limit is {max_pages}.")

    pages: list[PageText] = []
    empty: list[int] = []
    for number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:  # pypdf can raise many internal errors on odd pages
            text = ""
        if text.strip():
            pages.append(PageText(number, text))
        else:
            empty.append(number)
    return ExtractionResult(pages=pages, page_count=page_count, pages_without_text=empty)


def extract_docx(data: bytes) -> ExtractionResult:
    try:
        doc = DocxDocument(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError("The DOCX file could not be read.") from exc
    blocks = [p.text for p in doc.paragraphs]
    # Include table cell text so tables are not silently lost.
    for table in doc.tables:
        for row in table.rows:
            blocks.append(" | ".join(cell.text.strip() for cell in row.cells))
    # DOCX has no fixed pagination; everything is reported as page 1.
    return ExtractionResult(pages=[PageText(1, "\n\n".join(blocks))], page_count=1)


def extract_txt(data: bytes) -> ExtractionResult:
    for encoding in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    return ExtractionResult(pages=[PageText(1, text)], page_count=1)


def extract_text(data: bytes, file_type: str, max_pdf_pages: int) -> ExtractionResult:
    if file_type == "pdf":
        return extract_pdf(data, max_pdf_pages)
    if file_type == "docx":
        return extract_docx(data)
    if file_type == "txt":
        return extract_txt(data)
    raise ExtractionError(f"Unsupported file type: {file_type}")
