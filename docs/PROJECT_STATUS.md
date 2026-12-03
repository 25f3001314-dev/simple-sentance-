# Project status

_Last updated: 2026-12-03_

## Done (Phases 2, 3, 4-basic, 6)
- **Backend** (FastAPI + SQLAlchemy/SQLite): register/login (scrypt hashes, JWT),
  document upload with size limit, extension + magic-byte checks and filename
  sanitising; per-user access control (other users get 404).
- **Extraction**: PDF (pypdf), DOCX (incl. tables), TXT. Paragraphs keep page
  numbers; pages without a text layer are reported, not dropped.
- **Grammar**: pluggable engines. Built-in conservative rules (a/an, repeated
  words, space before punctuation, capitalisation, wordy phrases, long
  sentences) work offline; a LanguageTool client is used when
  `LEXIS_LANGUAGETOOL_URL` is set.
- **AI detection**: Fast-DetectGPT with GPT-2 (ONNX, CPU), calibrated on HC3.
  Shows "% of text that appears AI-generated" + per-paragraph highlights.
  Strong on ChatGPT-3.5 text, weaker on GPT-4, poor on paraphrased text —
  see MODEL_EVALUATION.md. Enabled when `LEXIS_AI_DETECTOR_MODEL_DIR` is set
  (the Docker image downloads the pinned model).
- **Frontend** (React + Vite + Tailwind): ad-style intro animation, landing
  page, login/register, dashboard, upload, documents list, analysis workspace
  (inline highlights, accept/dismiss, filters), settings, methodology;
  responsive. Downloads: Markdown report and corrected text.
- **Tests**: 10 backend tests (auth, upload, PDF extraction, validation,
  access control, segmentation). Frontend type-checks and builds.

## Added since (0.5 – 0.8)
- Local grammar model (GECToR, proofbird/gector-bert-en) on every document, alongside the
  rules; five-step context-aware Sarvam proofreading (opt-in); meaning-checked rewriting.
- Sources tab: claims that may need a source, source finder (OpenAlex/Crossref, APA/MLA/
  Chicago), originality check (Wikipedia + OpenAlex). docs/CITATION_EVALUATION.md.
- Editor-style workspace (tabs, resizable panel, zoom, focus/full screen), collapsible
  sidebar, restart recovery. Tests: 55 backend + Playwright journeys (`frontend/e2e`).

## AI proofreading (Sarvam AI)
- Optional per upload (consent checkbox, shown only when `SARVAM_API_KEY` is set).
- Key check script: `backend/sarvam_check.py` (verified working by the user on 2026-12-02).
- On Hugging Face, set `SARVAM_API_KEY` as a Space secret.
- Not yet measured: latency/cost on long documents, rate limits.

## Not done yet / next
1. Improve AI detection on newer models and paraphrased text (MODEL_EVALUATION.md, "Next steps").
2. OCR for scanned PDFs (Tesseract).
3. Rate limiting, Alembic migrations, periodic cleanup of stored uploads.
4. PDF report export and a DOCX corrected-document export.
5. Run the Playwright journeys in CI (they exist; CI does not yet).

## Known limitations
- Analysis runs in a FastAPI background task (in-process). Fine for one server;
  move to a job queue before scaling out.
- Built-in grammar rules are basic; LanguageTool is needed for real coverage.
