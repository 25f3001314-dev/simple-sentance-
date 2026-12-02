---
title: Lexis Document Intelligence
emoji: 📄
colorFrom: gray
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# Lexis — Document Intelligence

A Grammarly-style web app: upload a PDF/DOCX/TXT, get grammar and clarity
feedback with page references, accept or dismiss each suggestion, and download
a report. AI-content detection is the next major phase (see `docs/`).

## Quick start (local)

```bash
# Backend (Python 3.12+)
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend (Node 20+), in another terminal
cd frontend
npm install
npm run dev          # http://localhost:5173 (proxies /api to :8000)
```

Optional, better grammar checking: run a LanguageTool server and point the backend at it:

```bash
docker run -d -p 8010:8010 erikvl87/languagetool
export LEXIS_LANGUAGETOOL_URL=http://localhost:8010
```

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q
cd frontend && npm run build && npm run lint
```

## Repository layout

| Path | What it holds |
| --- | --- |
| `backend/app/api` | HTTP routes (auth, documents) |
| `backend/app/services/documents` | Upload validation, text extraction, segmentation |
| `backend/app/services/grammar` | Grammar engines behind one interface |
| `backend/app/services/ai_detection` | AI-detector interface (detectors land in Phase 5) |
| `frontend/src/pages` | Landing, login, dashboard, upload, workspace, settings, methodology |
| `frontend/src/features` | Auth state and document-analysis UI pieces |
| `docs/` | Status, plan, architecture, research notes and decisions — read these first |

## Project documents

Start with [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md). The other files in `docs/`
record the plan, architecture, research and decisions so any developer (or LLM)
can pick the project up without the original conversation.
