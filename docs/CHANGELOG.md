# Changelog

## 0.5.0 — 2026-12-03
- Rewriting: select text (or use "Rewrite sentence" in a suggestion) and choose
  Clearer, Shorter, Professional or Natural. Up to three options, each checked for
  unchanged meaning; accepted rewrites appear in the text and the corrected download.
- Meaning guard shared by proofreading and rewriting: edits that change numbers,
  negation, citations or protected terms are dropped; clarity/style edits and rewrites
  also may not change certainty (may/must).
- Document context now includes tone (formal / neutral / informal).
- Landing page credits list only what Lexis actually uses.

## 0.4.0 — 2026-12-02
- Click a highlight to get its suggestion right there: best fix, up to two
  alternatives (any can be accepted), explanation, Accept / Dismiss.
- Context-aware AI proofreading: one call reads the document's domain, topic,
  English variety and protected technical terms; each paragraph is checked with
  that context and its neighbours, and returns its key points (shown in the popover).
- Stricter verification of AI fixes: no changed numbers, no edits to protected
  terms, spelling fixes must resemble the original word, low-confidence fixes dropped.
- Landing: live spelling-fix demo (random 5–10 of 100 per visit), pixel-dissolve
  hopping feature cards, feature pills linked by dotted arrows, centred CTA band.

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
