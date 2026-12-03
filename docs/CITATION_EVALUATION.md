# Citations, sources and originality — how they work and how well

Three features in the **Sources** tab of the workspace:

1. **Claims that may need a source** (every document, on our server, nothing sent out).
2. **Find sources** for a flagged claim or any selected passage (only on click).
3. **Originality check**: how much of the text matches published text word for word
   (only on click).

They are modelled on what Grammarly's Citation Finder and plagiarism checker do
(flag claims, suggest sources with formatted citations, give a matched-text share with
the matching sources), rebuilt from free, open scholarly indexes. Nothing here imitates
Grammarly's interface or wording.

## Why no Gemini / Grok

| Option | Why not (Dec 2026) |
| --- | --- |
| Gemini API, free tier | Google's terms let free-tier prompts be used to improve its products and be read by human reviewers. That breaks our rule that a document goes only where the user agreed. The paid tier costs money we have not approved. |
| Grok (xAI) API | No free API tier. |
| Commercial plagiarism APIs (Copyleaks, etc.) | Paid per page. |

None of the three features needs a language model to work. The only model step is
optional: when the user has already turned on AI proofreading (consent to Sarvam AI,
which Lexis uses already), Sarvam labels each found source as *supports*,
*contradicts* or *related*, from its abstract. If that call fails, sources are shown
without labels.

## 1. Claims that may need a source

`backend/app/services/citations/claims.py`. A sentence is flagged when it

- has at least 8 words, is not a question, and
- shows a clear sign of relying on outside evidence: *"previous studies have shown"*,
  *"has been reported"*, *"was first proposed by"*, a large count ("300 million"), or a
  rate/percentage **together with** a population word ("worldwide", "each year",
  "adults"), or two different weaker signs together ("well known" + "leading cause"), and
- has no citation — `[12]`, `(Smith et al., 2020)`, `Smith (2020)`, superscript numbers,
  `(4).` — and the next sentence has none either (a citation often covers the sentence
  before it), and it is not a follow-on ("These studies…", "Moreover…") of a cited
  sentence.

Never flagged: the writer's own work ("we found", "in this study", "here"), pointers
to the writer's tables, figures and sections, and anything after a *References* heading.

**Data.** CiteWorth (Wright & Augenstein, 2021; CC-BY-NC-4.0, used for evaluation only,
not shipped): 1.2 M sentences from published papers in ten fields with citations
removed, each labelled by whether the authors had cited it. Tuned on dev, measured
once on test.

| Test split (118,185 sentences) | |
| --- | --- |
| Share of sentences cited by the authors (base rate) | 31.5 % |
| Share flagged by Lexis | 2.8 % |
| **Precision** (flagged sentences the authors had cited) | **70.7 %** [69.2–72.3] |
| Recall | 6.2 % |
| Precision by field | 63 % (Economics, Engineering) – 77 % (Psychology) |
| Precision by kind | research 73.7 %, statistic 58.7 % |

Manual check of 30 test sentences that Lexis flagged and the authors had *not* cited:
20 still read as claims that need a source. So real precision for the user is higher
than 70 %.

Choice made: precision over recall. A writer who sees many false "needs a source" flags
stops reading them. The tab says plainly that this is a prompt, not an audit, and that
any sentence can be selected to look for sources.

## 2. Find sources

`backend/app/services/citations/sources.py`.

1. Only the claim's topic words are sent (no stopwords, no claim words like "shown",
   no generic words like "results"), at most 10, to **OpenAlex** (`/works?search=`,
   not retracted, English). If OpenAlex fails or is over budget, **Crossref**
   (`query.bibliographic`). If fewer than 5 results, a shorter query (6, then 4 words).
2. The 25 results are re-ranked on our server: share of claim terms covered, best
   abstract-sentence similarity, title similarity (bag of stems, cosine), plus a small
   bonus for citation count. Below 0.3 relevance a result is dropped.
3. Top 5 shown with the abstract sentence closest to the claim, a free-PDF link where
   OpenAlex has one, and the reference in **APA 7, MLA 9 and Chicago author-date**, plus
   an in-text citation the user can insert.

**Self-retrieval test.** PubMedQA (test, 200 abstracts): the conclusion sentence of a
paper was used as the claim; did the paper itself come back?

| | |
| --- | --- |
| Paper ranked first | **137 / 200 (68.5 %)** |
| Paper in top 5 | 139 / 200 |
| No source shown | 33 / 200 |
| Time | 0.42 s per claim |

**Labels in the product.** Because topic overlap is not evidence, every found paper is
shown as "Related · not checked" unless the optional AI review read its abstract; only then
can it say "Supports (abstract)", "Contradicts" or "Related only".

**Manual check** of 20 cited CiteWorth claims (2 per field): first suggestion on topic
for 13/20; it directly backs the claim for about 7/20 (3 more partly). Vague claims
("several methods have been proposed") get weak results. This is why the UI says "read
a source before you cite it".

## 3. Originality check

`backend/app/services/citations/originality.py`, run as a background job.

1. Up to 40 sentences (10+ words, mostly letters, outside the references), spread over
   the document.
2. For each, the middle **8 words** are searched as an exact phrase in **Wikipedia**
   (`srsearch` with quotes, 3 pages) and in **OpenAlex** titles and abstracts
   (`title_and_abstract.search:"…"`, 3 works). Only those 8 words leave the server.
3. Each returned text is compared with the sentence on our server. A sentence matches
   only where **at least 10 words in a row** are identical **and** they cover at least
   **40 %** of the sentence. This removes stock phrases ("is a powerful tool for
   improving the performance of").
4. Score = matched words / checked words. Sources are listed with their matched words;
   matched passages are highlighted.

**Data.** Built from MAGE (human and machine text in many domains) and PubMedQA:
sentences copied from Wikipedia articles and from scholarly abstracts, the same copies
with every 7th word dropped (light rewording), and unpublished text (Reddit posts,
machine-written news, science and Wikipedia-topic text) that should not match.

| Test split | Matched |
| --- | --- |
| Copied from scholarly abstracts (n = 56) | **96.4 %** [87.9–99.0] |
| Copied from Wikipedia (n = 40, subsample) | **52.5 %** [37.5–67.1] |
| Unpublished text (n = 150) — false matches, scholarly index | **0.7 %** (1 sentence) [0.1–3.7] |
| Unpublished text (n = 40) — false matches, Wikipedia | **0 %** [0–8.8] |
| Lightly reworded copies (n = 39) | **0 %** |

The one false match was a machine-written sentence ending in a stock list ("… in various
fields, including computer vision, natural language processing, and speech recognition").

The Wikipedia part was measured on an 80-sentence subsample (40 copied, 40 unpublished),
because Wikipedia's per-IP rate limit made the full set impractical from a shared
cloud IP. Every one of the 19 missed copies got **no search result at all**: the
comparison itself never failed on a returned page. The copied sentences come from
SQuAD (Wikipedia as of 2016), so many have likely been edited since; at least one
is not encyclopedia text at all (label noise). We did not verify each case, so treat
52.5 % as a lower bound for text copied from current Wikipedia, not a measured rate.

### Limits (stated in the product)

- Not the whole web: no paywalled full texts, most websites, or other students' work.
- Reworded copying is not detected (0 % above). A low score does not prove originality.
- A match may be a quotation the writer has already cited.
- Wikipedia's API limits requests per IP (2026 global limits; we saw HTTP 429 with
  `Retry-After` 7–35 s on a shared IP). Lexis waits once (≤ 5 s); if it still fails,
  that index is skipped and the report says so. Setting `LEXIS_HTTP_CONTACT` (an
  operator contact, never a user's address) puts it in the User-Agent, which Wikimedia
  rate-limits less.

## Cost and keys

- OpenAlex: since Feb 2026 a free API key is expected; without one the daily allowance
  is about $0.10 (a search costs $0.001, about 100 searches a day), with a free key
  about $1/day. Set `OPENALEX_API_KEY` on the server. No paid plan is used.
- Crossref and Wikipedia: free, no key.
- Rate limits per user: 30 source searches per 10 minutes, 5 originality checks per hour.

## Privacy

- Claim detection: local.
- Find sources: topic words only, on click.
- Originality: 8-word phrases from up to 40 sentences, on click; the user is told before.
- AI source labels: only with the document's existing AI-proofreading consent.
- No document text in logs; a failed originality job logs only the document id.

## Reproduce

Scripts in `research/citation_eval/` (see its `results.md`). They need the datasets
downloaded by hand (CiteWorth, PubMedQA, MAGE) and network access to the indexes.
