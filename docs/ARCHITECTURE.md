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
`pages/` are routes; `features/` hold domain UI (auth, documents);
`services/api.ts` is the only place that calls the backend.
