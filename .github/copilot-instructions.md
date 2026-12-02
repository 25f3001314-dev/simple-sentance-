# Project context for AI assistants (GitHub Copilot, Claude, others)

**Lexis** is a Grammarly-style document analysis web app. A user uploads a
PDF/DOCX/TXT and gets (1) grammar, spelling, punctuation and clarity feedback
with one-click fixes, and (2) an estimate of how much of the text looks
AI-generated. It is NOT only an AI detector — grammar checking is a core feature.

Read `docs/PROJECT_STATUS.md` first; `docs/` is the source of truth
(ARCHITECTURE, DECISIONS, MODEL_EVALUATION, IMPLEMENTATION_PLAN, CHANGELOG).

## Stack
- `backend/` — Python 3.12+, FastAPI, SQLAlchemy (SQLite by default), pypdf, python-docx.
- `frontend/` — React + TypeScript + Vite + Tailwind CSS v4, react-router.
- `research/` — scripts that calibrate and evaluate the AI detector.
- `Dockerfile` — one container: builds the frontend, serves it from FastAPI on port 7860
  (deployed to a Hugging Face Space).

## How a document is processed
1. `POST /api/documents` (backend/app/api/documents.py): size limit, extension +
   magic-byte check, filename sanitising, stored under a random name.
2. Background task: `services/documents/extraction.py` extracts text per page
   (PDF paragraph breaks are inferred from vertical gaps between lines), then
   `segmentation.py` splits paragraphs and keeps page numbers.
3. `services/analysis.py` runs:
   - **Grammar** (`services/grammar/`): `basic_rules.py` (offline rules) or a
     self-hosted LanguageTool server (`LEXIS_LANGUAGETOOL_URL`). If the user ticked
     "AI proofreading", `combined.py` adds `sarvam_checker.py` (Sarvam AI,
     model `sarvam-105b-conversations`). Every AI issue is verified: the quoted text
     must exist in the paragraph, the fix must change it, whitespace-only fixes are
     dropped, and rule issues win on overlap.
   - **AI detection** (`services/ai_detection/fast_detectgpt.py`): Fast-DetectGPT
     with GPT-2 (ONNX Runtime, CPU), calibrated by `calibration.json`. Headline =
     share of words in paragraphs with P(AI) ≥ threshold. Paragraphs < 50 words
     are not scored.
4. Frontend polls `GET /api/documents/{id}` and shows highlights, accept/dismiss,
   AI panel, and downloads (Markdown report, corrected text).

## Rules for changes
- Keep modules small and typed; add/adjust tests in `backend/tests/` (pytest).
- Never hardcode secrets. Config comes from env vars with prefix `LEXIS_`
  (see `backend/app/core/config.py`, `backend/.env.example`); the Sarvam key is
  `SARVAM_API_KEY`. `backend/.env` is gitignored — never commit it.
- Document text must not be logged, and must not be sent to an external API
  unless the user opted in for that upload (`ai_proofreading` flag).
- Do not show an AI-detection score that has not been evaluated. If you change
  the detector or its model, re-run `research/evaluate_ai_detector.py` (and the
  `_ood` script) and update `docs/MODEL_EVALUATION.md`.
- AI-detection results are estimates, never proof of authorship; keep that
  wording in the UI.
- Prefer pypdf over PyMuPDF (AGPL licence).

## Run and test
```bash
cd backend && python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/uvicorn app.main:app --reload --port 8000
cd frontend && npm install && npm run dev   # http://localhost:5173, proxies /api
npm run build && npm run lint
```
AI detection needs the model: set `LEXIS_AI_DETECTOR_MODEL_DIR` to a folder with
`tokenizer.json` and `onnx/model.onnx` from `Xenova/gpt2` (commit bf2c7f0).

## Known gaps (good next tasks)
- AI detector is weak on newer models (GPT-4: 74% recall, 12% false positives)
  and on paraphrased text (11% recall). See docs/MODEL_EVALUATION.md "Next steps".
- Free Hugging Face Space storage is wiped on restart (accounts/documents lost);
  move to a hosted Postgres via `LEXIS_DATABASE_URL`.
- OCR for scanned PDFs, rate limiting, PDF report export, frontend tests.
