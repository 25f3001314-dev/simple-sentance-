# Changelog

## 0.3.0 — 2026-12-02
- AI-content detection: Fast-DetectGPT (GPT-2, ONNX Runtime, CPU) with HC3
  calibration; "% of text AI-like" on dashboard, document list and workspace;
  per-paragraph scores and highlights. Evaluation in docs/MODEL_EVALUATION.md.

## 0.2.0 — 2026-12-02
- Optional AI proofreading with Sarvam AI, merged with rule results and verified
  against the source text; AI badge on issues; opt-in on upload.

## 0.1.1 — 2026-12-02
- Docker image for Hugging Face Spaces (frontend served by the API process).
- PDF paragraphs detected from vertical line gaps (PDFs have no blank lines).
- Tokens carry the account email, so a token can't unlock a different account
  that reuses the same id after a database reset.
- Frontend logs out automatically on 401 and explains why on the login page.

## 0.1.0 — 2026-12-02
- Backend: auth, secure upload, PDF/DOCX/TXT extraction with page references,
  grammar analysis (built-in rules + LanguageTool client), AI-detection interface.
- Frontend: intro animation, landing, login/register, dashboard, upload,
  document list, analysis workspace with accept/dismiss, settings, methodology.
- Docs: status, plan, architecture, research notes, decisions.
