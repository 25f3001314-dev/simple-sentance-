import io

from pypdf import PdfWriter
from pypdf.generic import NameObject, StreamObject, DictionaryObject

SAMPLE = ("Histopathology is a important branch of medical science.  It studies tissues "
          "under a microscope .\n\nDue to the fact that many diseases cannot be seen, the the "
          "examination of tissue is essential.")


def _make_pdf(text: str) -> bytes:
    """Build a one-page PDF with a real text layer, without extra dependencies."""
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    stream = StreamObject()
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_upload_txt_is_analyzed(client, auth_headers):
    resp = client.post("/api/documents", headers=auth_headers,
                       files={"file": ("../../etc/notes.txt", SAMPLE.encode(), "text/plain")})
    assert resp.status_code == 201
    doc = resp.json()
    assert doc["original_filename"] == "notes.txt"

    detail = client.get(f"/api/documents/{doc['id']}", headers=auth_headers).json()
    assert detail["status"] == "analyzed"
    assert len(detail["paragraphs"]) == 2
    rules = {i["rule_id"] for i in detail["analysis"]["grammar"]["issues"]}
    assert {"A_VS_AN", "SPACE_BEFORE_PUNCT", "WORDY_PHRASE", "REPEATED_WORD"} <= rules
    assert detail["analysis"]["ai_detection"]["status"] == "not_configured"


def test_upload_pdf_extracts_page_text(client, auth_headers):
    pdf = _make_pdf("Tissue samples are fixed in formalin.")
    resp = client.post("/api/documents", headers=auth_headers, files={"file": ("a.pdf", pdf, "application/pdf")})
    detail = client.get(f"/api/documents/{resp.json()['id']}", headers=auth_headers).json()
    assert detail["status"] == "analyzed"
    assert detail["page_count"] == 1
    assert "formalin" in detail["paragraphs"][0]["text"]
    assert detail["paragraphs"][0]["page"] == 1


def test_rejects_fake_pdf_and_bad_extension(client, auth_headers):
    fake = client.post("/api/documents", headers=auth_headers, files={"file": ("x.pdf", b"hello", "application/pdf")})
    assert fake.status_code == 415
    exe = client.post("/api/documents", headers=auth_headers, files={"file": ("x.exe", b"MZ..", "application/octet-stream")})
    assert exe.status_code == 415


def test_other_users_cannot_see_document(client, auth_headers):
    doc_id = client.post("/api/documents", headers=auth_headers,
                         files={"file": ("a.txt", b"Some text here.", "text/plain")}).json()["id"]
    other = client.post("/api/auth/register",
                        json={"email": "other@example.com", "full_name": "O", "password": "password123"}).json()
    resp = client.get(f"/api/documents/{doc_id}", headers={"Authorization": f"Bearer {other['access_token']}"})
    assert resp.status_code == 404


def test_delete_document(client, auth_headers):
    doc_id = client.post("/api/documents", headers=auth_headers,
                         files={"file": ("a.txt", b"Some text here.", "text/plain")}).json()["id"]
    assert client.delete(f"/api/documents/{doc_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/documents/{doc_id}", headers=auth_headers).status_code == 404


def _make_pdf_lines(lines: list[tuple[int, str]]) -> bytes:
    """One-page PDF with each (y, text) line drawn at its own baseline."""
    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    ops = "".join(f"BT /F1 12 Tf 72 {y} Td ({text}) Tj ET\n" for y, text in lines)
    stream = StreamObject()
    stream.set_data(ops.encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_pdf_paragraphs_split_on_vertical_gaps():
    """PDFs have no blank lines between paragraphs; a larger vertical gap must start a new one."""
    from app.services.documents.extraction import extract_pdf
    from app.services.documents.segmentation import split_paragraphs

    pdf = _make_pdf_lines([(720, "First paragraph line one"), (706, "first paragraph line two."),
                           (674, "Second paragraph line one"), (660, "second paragraph line two."),
                           (646, "second paragraph line three.")])
    paragraphs = split_paragraphs(extract_pdf(pdf, 10).pages)
    assert [p.text for p in paragraphs] == [
        "First paragraph line one first paragraph line two.",
        "Second paragraph line one second paragraph line two. second paragraph line three.",
    ]


def test_ai_proofreading_is_not_recorded_when_the_server_has_no_ai_key(client, auth_headers):
    resp = client.post("/api/documents", headers=auth_headers, data={"ai_proofreading": "true"},
                       files={"file": ("a.txt", SAMPLE.encode(), "text/plain")})
    assert resp.status_code == 201 and resp.json()["ai_proofreading"] is False


def test_work_interrupted_by_a_restart_is_marked_failed(client, auth_headers):
    from app.api.documents import INTERRUPTED_MESSAGE, recover_interrupted
    from app.db import SessionLocal
    from app.models import Document

    ids = [client.post("/api/documents", headers=auth_headers,
                       files={"file": (f"{n}.txt", SAMPLE.encode(), "text/plain")}).json()["id"] for n in "ab"]
    db = SessionLocal()
    stuck, checking = db.get(Document, ids[0]), db.get(Document, ids[1])
    stuck.status = "extracted"
    checking.analysis = {**checking.analysis, "originality": {"status": "running", "started_at": "2026-01-01T00:00:00+00:00"}}
    db.commit(); db.close()

    assert recover_interrupted() >= 2
    first = client.get(f"/api/documents/{ids[0]}", headers=auth_headers).json()
    second = client.get(f"/api/documents/{ids[1]}", headers=auth_headers).json()
    assert first["status"] == "failed" and first["error_message"] == INTERRUPTED_MESSAGE
    assert second["status"] == "analyzed" and second["analysis"]["originality"]["status"] == "failed"
