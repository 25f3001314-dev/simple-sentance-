# Architecture

```
Browser (React SPA)
   │  /api/* (JSON, Bearer JWT)
   ▼
FastAPI app (backend/app)
   ├── api/auth.py          register / login / me
   ├── api/documents.py     upload → background processing → poll detail
   ├── api/citations.py     find sources (on click) · originality check (background job)
   └── services/
        ├── documents/      upload_validation → extraction → segmentation
        ├── grammar/        GrammarChecker protocol
        │     ├── basic_rules.py          (offline fallback)
        │     ├── languagetool_client.py  (self-hosted LT server)
        │     ├── gector.py               (local GECToR model, ONNX; every document)
        │     ├── sarvam_checker.py       (opt-in AI: context → paragraph → topic → grammar → meaning)
        │     └── combined.py             (rules win overlaps; AI reviews GECToR suggestions)
        ├── ai_detection/   AIDetector protocol (detectors: Phase 5)
        ├── citations/      claims.py (local) · sources.py (OpenAlex/Crossref, APA/MLA/Chicago)
        │                   · originality.py (Wikipedia + OpenAlex phrase search, local matching)
        └── analysis.py     runs engines, builds the stored JSON result
   ▼
SQLite (users, documents + analysis JSON)   storage/uploads (original files)
```

## Processing flow
1. `POST /api/documents` validates size, extension and magic bytes, stores the
   file under a random name and returns immediately (`status=uploaded`).
2. A background task extracts text per page, splits paragraphs (keeping page
   numbers) → `extracted`, then runs grammar + AI detection → `analyzed`
   (or `failed` with a user-safe message).
3. The frontend polls `GET /api/documents/{id}` until the status is final.

## Key interfaces
- `GrammarChecker.check(paragraph_index, text) -> list[GrammarIssue]`
  (offsets are relative to the paragraph; severity is `error` or `suggestion`).
- `AIDetector.detect([(index, text)]) -> list[ParagraphDetection]`
  (`ai_probability=None` when a paragraph cannot be classified).

## Frontend
`pages/` are routes; `features/` hold domain UI (auth, documents, workspace);
`services/api.ts` is the only place that calls the backend.

- `layouts/AppLayout.tsx` — collapsible sidebar (Dashboard, Upload, Documents, Grammar,
  Sources, Settings + account menu) and the focus-mode context.
- `pages/DocumentWorkspacePage.tsx` — one workspace per document (remounted on switch):
  tab bar, layout toolbar, document text, `Splitter`, side panel (Grammar / Sources / AI).
  The side-panel tab is in the URL (`?tab=sources`).
- `features/workspace/prefs.ts` — layout preferences and open documents in localStorage
  (`lexis.panelWidth`, `lexis.panelOpen`, `lexis.detailsOpen`, `lexis.zoom`,
  `lexis.sidebarCollapsed`, `lexis.openDocs`, `lexis.lastDoc`). No document text is stored.

## External services and failure behaviour
| Feature | Service | When | If it fails |
| --- | --- | --- | --- |
| AI proofreading, rewrite, source labels | Sarvam AI (`SARVAM_API_KEY`) | upload consent / click | option hidden without a key; per paragraph falls back to rules |
| Find sources | OpenAlex → Crossref | click | one wait on 429 (Retry-After ≤ 5 s), then the other index, then a 502 with a clear message |
| Originality | Wikipedia + OpenAlex | click (background job) | an index that fails is skipped and named; if all fail the check fails (never 0 %) |
| Grammar model, AI detector | local ONNX models | every document | not loaded → rules only / "not available" |

At startup, documents left `uploaded`/`extracted` and originality checks left `running`
by a restart are marked failed so the page never polls forever. This assumes one server
process (as on the Space); with several workers it would need a job table instead.
