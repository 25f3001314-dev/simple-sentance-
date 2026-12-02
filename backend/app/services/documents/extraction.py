"""Text extraction from uploaded files.

Each extractor returns a list of ``PageText`` so every paragraph can later be
traced back to its page. PDF extraction uses pypdf (BSD licence) rather than
PyMuPDF (AGPL) to keep closed-source deployment possible; see docs/DECISIONS.md.

Scanned PDFs (pages without a text layer) are reported via
``pages_without_text`` instead of being dropped silently. OCR is a planned
follow-up (Tesseract).
"""
import io
import statistics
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


# A vertical gap this many times larger than the page's typical line spacing
# marks a paragraph break. PDFs rarely contain blank lines between paragraphs;
# the break is only visible as extra space.
PARAGRAPH_GAP_FACTOR = 1.35
# Lines whose baselines differ by less than this (PDF points) are the same line.
SAME_LINE_TOLERANCE = 2.0


def _page_text_with_paragraph_breaks(page) -> str:
    """Rebuild page text, inserting a blank line wherever the vertical gap between lines is unusually large."""
    fragments: list[tuple[float, str]] = []

    def visit(text, cm, tm, _font, _size):
        if text:
            # Baseline y in page space: text matrix combined with the current transformation matrix.
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            fragments.append((y, text))

    plain = page.extract_text(visitor_text=visit) or ""
    if not fragments:
        return plain

    # Group fragments into lines by baseline, preserving reading order.
    lines: list[tuple[float, str]] = []
    for y, text in fragments:
        if lines and abs(lines[-1][0] - y) < SAME_LINE_TOLERANCE:
            lines[-1] = (lines[-1][0], lines[-1][1] + text)
        else:
            lines.append((y, text))
    lines = [(y, t.strip("\n")) for y, t in lines if t.strip()]
    if len(lines) < 3:
        return plain

    gaps = [abs(lines[i - 1][0] - lines[i][0]) for i in range(1, len(lines))]
    typical = statistics.median(gaps)
    if typical <= 0:
        return plain
    out = [lines[0][1]]
    for gap, (_, text) in zip(gaps, lines[1:]):
        out.append(("\n\n" if gap > typical * PARAGRAPH_GAP_FACTOR else "\n") + text)
    return "".join(out)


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
            text = _page_text_with_paragraph_breaks(page)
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
