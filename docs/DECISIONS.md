# Decisions

1. **pypdf instead of PyMuPDF** for PDF extraction — PyMuPDF is AGPL-3.0,
   which would force source release for a hosted closed-source product.
   pypdf (BSD) is sufficient for text-layer PDFs.
2. **External engines run as services or libraries, not copied code** —
   e.g. LanguageTool via its HTTP server; preserves licences and keeps the repo small.
3. **No AI score until validated** — the detector slot returns
   `not_configured` rather than a heuristic number that users might trust.
4. **Paragraphs under 50 words are not AI-scored** — short text is unreliable
   for statistical detectors.
5. **SQLite + JSON analysis column** for the MVP — analysis is written once and
   read whole; switch to PostgreSQL via `LEXIS_DATABASE_URL` when deploying.
6. **stdlib scrypt for passwords** — avoids native bcrypt build issues; parameters
   follow RFC 7914 interactive values.
7. **Product name "Lexis"** and an original visual design inspired by modern
   minimal SaaS landing pages; no third-party branding or assets are used.
8. **AI proofreading = rules first, AI second, verified** — Sarvam AI
   (`sarvam-105b-conversations`, JSON output) runs only when the user opts in per
   upload. Each AI issue must quote text that exists verbatim in the paragraph;
   unchanged or whitespace-only "fixes" are dropped (the first live test showed the
   model inventing a spacing error). Overlaps with rule issues are dropped, and AI
   failures fall back to rules. Sarvam docs were unreachable from the dev
   container; the API shape was taken from the installed `sarvamai` SDK (0.1.50).
9. **ONNX Runtime instead of PyTorch for the detector** — PyTorch's PyPI wheel
   pulls several GB of CUDA libraries; ONNX Runtime is ~15 MB and runs GPT-2 on
   the free CPU Space. The model is pinned to a commit so calibration stays valid.
10. **Headline = share of text in AI-like paragraphs** (Grammarly-style "% of
    text"), plus a word-weighted mean probability kept in the API. Threshold is
    never below 0.5, so tuning can only make the detector more cautious.
11. **Rewrites are meaning-checked twice, and fail closed** — deterministic guards
    (numbers, negation, certainty words, citations, protected terms, length per goal)
    then an independent model call that compares each rewrite with the original.
    If that check can't run, no rewrite is shown. Rewriting runs only when the user
    asks for it (selection or "Rewrite sentence"), with a per-user rate limit because
    each request is a paid API call.
12. **Local grammar model = proofbird GECToR, with an edit-kind whitelist** — three
    GECToR versions were compared on the same decoder and test sets
    (docs/GRAMMAR_MODEL_EVALUATION.md). The official Grammarly RoBERTa model corrects far
    more learner English, but on published professional writing it changed 11.8 % of
    sentences (4.2 % even at strict thresholds with our guards), including wrong ones
    ("data were" → "was", tense changes); proofbird/gector-bert-en changed 0.8 %. It is
    also Apache-2.0, ONNX and uses dependencies we already ship. The gotutiyan port is
    non-commercial only. A second model was therefore *not* added: it did not test
    better on the writing Lexis is for. Only edit kinds that tested precise reach the
    user; content-word swaps, deletions and contraction expansions are dropped, and
    ambiguous verb repairs ("were evaluate") offer both readings instead of guessing.
13. **The AI reviews local-model suggestions in context** — when AI proofreading is on,
    the paragraph call also lists the grammar model's suggestions and the language model
    keeps or rejects each one (its reason becomes the explanation). If that call fails,
    the suggestions stay: they already passed the deterministic guards.
14. **Citations and originality from open indexes, no new LLM** — Gemini's free tier may
    use prompts for training and human review, Grok has no free API, plagiarism APIs are
    paid. Claim detection is local cue matching tuned for precision (70.7 % on CiteWorth
    test vs a 31.5 % base rate; recall 6 %). Sources come from OpenAlex/Crossref and are
    re-ranked locally. Originality sends only 8-word phrases to Wikipedia and OpenAlex and
    counts a sentence only when 10+ identical words in a row cover 40 % of it, so stock
    phrases do not count (0.7 % false matches on unpublished text). Reworded copying is
    not detected and the UI says so. Details: docs/CITATION_EVALUATION.md.
15. **Workspace layout without new dependencies** — tabs, splitter, zoom, focus and full
    screen are ~250 lines of React using pointer events and the Fullscreen API; a
    panel library was not needed. The document keeps page-level scrolling (only the side
    panel scrolls on its own) so the existing popovers, anchored to page coordinates,
    stay correct. Layout preferences live in localStorage, never document text.
16. **Methodology leaves the navigation, not the product** — the explanation and the
    measured numbers stay as "How Lexis works" (account menu and "How it works" links),
    because users need them to read scores correctly; the nav now names what users do
    (Grammar, Sources).
17. **No terminal panel** — Lexis has none and none was added: a shell in a web app for
    ordinary users would be a security hole, and nothing in the product needs one.
18. **Fail closed on outside services** — an originality check that compared nothing
    fails instead of showing 0 %; a source is "Supports" only after its abstract was read.
