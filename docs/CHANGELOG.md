# Changelog

## 0.8.0 — 2026-12-03
- Workspace like an editor: open documents as tabs, a draggable divider between the
  document and the side panel (keyboard too; double-click resets), hide/show the side
  panel and the document details, text zoom 80–160 %, "Expand workspace" (hides the app
  sidebar; Esc restores), browser full screen, and Reset layout. Layout is remembered.
- Sidebar: collapses to the Lexis button and expands again (remembered); new Grammar and
  Sources entries open the last document on that tab; account menu with Settings,
  "How Lexis works" and Log out. Methodology is no longer in the navigation; its content
  is the "How Lexis works" page (old /app/methodology links redirect).
- Sources: every found paper is labelled "Related · not checked" unless the AI review read
  its abstract ("Supports (abstract)", "Contradicts", "Related only").
- Fixes: the originality check reported 0 % when no index could be reached — it now fails
  with a clear message; Crossref rate limits (429) are now retried after Retry-After;
  documents (and originality checks) interrupted by a server restart no longer stay
  "processing" forever; a document no longer claims AI proofreading when the server has no
  AI key; claim underlines no longer break each sentence onto its own line.
- Tests: 4 new backend tests; Playwright journey script (`npm run e2e`).

## 0.7.0 — 2026-12-03
- Sources tab. Claims that may need a source are underlined (local check; 71 % precision
  on CiteWorth published papers). "Find sources" searches OpenAlex (Crossref as fallback)
  with the claim's topic words, re-ranks by abstract match, and gives APA 7 / MLA 9 /
  Chicago references with an in-text citation to insert. Any selected passage can be
  searched too. With AI proofreading on, Sarvam labels each source supports /
  contradicts / related.
- Originality check (on click): up to 40 sentences compared with Wikipedia and scholarly
  abstracts; percentage of matching text, matching sources, highlighted passages.
  Clear limits shown (not the whole web, rewording not detected).
- Methodology page: claims, sources and originality sections. Evaluation in
  docs/CITATION_EVALUATION.md.

## 0.6.0 — 2026-12-03
- Local grammar model on the server for every document: GECToR
  (proofbird/gector-bert-en, Apache-2.0, ONNX). Finds subject–verb agreement, article,
  verb-form, singular/plural, confused-word (its/it's, than/then) and repeated-word
  errors; tuned for minimum false corrections (0.8 % of sentences in published
  professional writing). "Grammar model" badge on its suggestions. Comparison of the
  three GECToR versions in docs/GRAMMAR_MODEL_EVALUATION.md.
- AI proofreading now works in five steps: document purpose and audience → paragraph
  key points and role → topic alignment → grammar judged in context (including a review
  of every grammar-model suggestion) → meaning preservation. Paragraph role and topic
  alignment appear in the suggestion popover.
- Fixes: advice without a fix ("long sentence") no longer hides the errors inside that
  sentence (highlights and AI results); "an RFE"/"an rCBF" and words after "i.e."/"vs."
  are no longer flagged by the basic rules.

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
