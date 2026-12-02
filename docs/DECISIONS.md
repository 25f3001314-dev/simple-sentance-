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
