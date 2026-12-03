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

Optional, the local grammar model (GECToR, ~430 MB; the Docker image downloads it):

```bash
mkdir -p models/gector && cd models/gector
for f in config.json tokenizer.json model.onnx verb-form-vocab.txt LICENSE NOTICE; do
  curl -fLO https://huggingface.co/proofbird/gector-bert-en/resolve/1b999f25dd798388efa517dd0ab7c8746b90b75c/$f
done
export LEXIS_GEC_MODEL_DIR=$PWD
```

Optional, better grammar checking: run a LanguageTool server and point the backend at it:

```bash
docker run -d -p 8010:8010 erikvl87/languagetool
export LEXIS_LANGUAGETOOL_URL=http://localhost:8010
```

Optional, citations and originality (on by default, free indexes):

```bash
export OPENALEX_API_KEY=...            # free key from openalex.org; without it ~100 searches/day
export LEXIS_HTTP_CONTACT=ops@example.org  # operator contact for the User-Agent (higher Wikipedia limits)
export LEXIS_CITATIONS_ENABLED=false   # turn the Sources endpoints off
```

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q
cd frontend && npm run build && npm run lint
# End-to-end journeys (needs the backend on :8000 and `npm run dev` on :5173; uses the installed Playwright)
cd frontend && npm run e2e                       # sidebar, upload, grammar, tabs, resizing, focus/full screen
cd frontend && npm run e2e -- --network          # also Find sources + originality against the real APIs
cd frontend && npm run e2e -- --apis-down        # with the APIs unreachable: clear errors, no fake results
```

## Hugging Face deployment

Pushes to `main` and `ccr-bf359cca-nshgsu`, or a manual run of the
**Deploy Hugging Face Space** workflow, deploy to the
[Bachao Space](https://huggingface.co/spaces/25f3001314/Bachao). Add a
Hugging Face write token as the GitHub repository Actions secret `HF_TOKEN`;
the workflow does not read `backend/.env`. The Space's `main` branch must
remain a fast-forward of the selected GitHub branch.

Secrets the app needs on the Space, manual push commands and post-deploy checks:
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Repository layout

| Path | What it holds |
| --- | --- |
| `backend/app/api` | HTTP routes (auth, documents, citations) |
| `backend/app/services/documents` | Upload validation, text extraction, segmentation |
| `backend/app/services/grammar` | Grammar engines behind one interface |
| `backend/app/services/citations` | Claims needing a source, source search, originality check |
| `backend/app/services/ai_detection` | AI-detector interface (detectors land in Phase 5) |
| `frontend/src/pages` | Landing, login, dashboard, upload, workspace, settings, methodology |
| `frontend/src/features` | Auth state, document-analysis UI pieces, workspace layout (tabs, splitter, prefs) |
| `frontend/e2e` | Playwright user-journey script |
| `docs/` | Status, plan, architecture, research notes and decisions — read these first |

## Project documents

Start with [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md). The other files in `docs/`
record the plan, architecture, research and decisions so any developer (or LLM)
can pick the project up without the original conversation.
