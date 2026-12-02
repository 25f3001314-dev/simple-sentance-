"""Validate uploaded files before anything parses them.

The client-supplied filename and content type are not trusted: the file type
is decided from the extension AND confirmed with the file's magic bytes.
"""
import re
from pathlib import PurePath

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
_PDF_MAGIC = b"%PDF-"
_ZIP_MAGIC = b"PK\x03\x04"  # DOCX is a ZIP container
_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._ -]")
MAX_FILENAME_LENGTH = 200


class UploadRejected(Exception):
    """Raised for files we refuse to process. Message is safe to show users."""


def sanitize_filename(name: str) -> str:
    base = PurePath(name.replace("\\", "/")).name  # strip any path components
    cleaned = _UNSAFE_FILENAME_CHARS.sub("_", base).strip(" .")
    return cleaned[:MAX_FILENAME_LENGTH] or "document"


def detect_file_type(filename: str, head: bytes) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadRejected("Only PDF, DOCX and TXT files are supported.")
    if ext == "pdf" and not head.startswith(_PDF_MAGIC):
        raise UploadRejected("This file does not look like a valid PDF.")
    if ext == "docx" and not head.startswith(_ZIP_MAGIC):
        raise UploadRejected("This file does not look like a valid DOCX document.")
    if ext == "txt" and b"\x00" in head and not head.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise UploadRejected("This file does not look like plain text.")
    return ext
