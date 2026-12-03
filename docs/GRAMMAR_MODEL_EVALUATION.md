# Model evaluation: local grammar model (GECToR)

**Question.** Which of the three public GECToR versions should Lexis run on the
server, and does adding more than one of them help?

**Answer.** Ship `proofbird/gector-bert-en` alone, behind an edit-kind whitelist
and guards (`backend/app/services/grammar/gector.py`). The other two find more
errors in learner English, but they change about 5–20× more sentences that were
already correct. That is the failure Lexis is built to avoid.

Scripts: `research/gec_comparison/` (results in `results.md` there).
Evaluated 2026-12-03 on CPU (4 shared cores). Decision: `DECISIONS.md` #12.

## Candidates

| Model | Weights | Licence | Size / runtime |
| --- | --- | --- | --- |
| `proofbird/gector-bert-en` @ `1b999f2` | bert-base-cased, 990 labels | Apache-2.0 | 434 MB ONNX, onnxruntime (already a dependency) |
| Grammarly official `roberta_1_gectorv2.th` | roberta-base, 5002 labels | repository Apache-2.0; weight licence not stated | 0.5 GB AllenNLP state dict, needs PyTorch |
| `gotutiyan/gector-roberta-base-5k` | roberta-base, 5k labels | **non-commercial only** | 0.5 GB safetensors, needs PyTorch |

Each model ran with its own published recipe. The Grammarly model also ran in a
"strict" mode that uses proofbird's thresholds (0.7 for the sentence and for
each edit). "+guards" means the same Lexis guards and edit-kind whitelist that
production uses, applied to that model's edits.

## Data

1. **Clean published text: false corrections.** 600 sentences per domain, 6–60
   words, each split half dev and half test. Guards were designed on dev only;
   every table reports test (300 per domain).

   | Domain | Source |
   | --- | --- |
   | Medical | PubMedQA abstracts (`pqa_labeled`) |
   | Science | MAGE `sci_gen` |
   | News | MAGE `xsum` |
   | Encyclopedia | MAGE `squad` |
   | General | MAGE `cmv` (Reddit) |

   "ALL-pro" means the four edited domains (1,200 test sentences); Reddit is
   reported separately because it contains real errors. Any change to these
   sentences is counted as a false correction.
2. **Injected errors: recall and precision on professional text.** One error per
   clean test sentence, 778 in total, in seven categories:

   | Category | Count | Example |
   | --- | --- | --- |
   | Agreement | 120 | is ↔ are |
   | Verb form | 120 | "was evaluated" → "was evaluate" |
   | Noun number | 58 | "several patients" → "several patient" |
   | Article | 120 | a ↔ an |
   | Spelling | 120 | letter swap, drop or double |
   | Repeated word | 120 | "the the" |
   | Confusable | 120 | its/it's, than/then, affect/effect |

   "Fixed" means the edits near the error restore the original sentence.
   "Collateral" counts edits anywhere else in the sentence.
3. **JFLEG test** (748 learner sentences, 4 human references each). Scored as
   word-level edit precision, recall and F0.5 against the best-matching
   reference. JFLEG is CC BY-NC-SA and is used for evaluation only.

## Results (test split)

### False corrections on clean text: share of sentences changed, with 95% Wilson CI

| System | ALL-pro (n=1200) | Medical | Science | News | Encyclopedia | General (Reddit) |
| --- | --- | --- | --- | --- | --- | --- |
| Basic rules, before this release | 3.2% [2.4–4.4] | 2.0% | 7.0% | 0.7% | 3.3% | 11.7% |
| Basic rules, this release | 2.4% [1.7–3.4] | 0.7% | 7.0% | 0.3% | 1.7% | 11.3% |
| Dictionary spell-check (pyspellchecker) | 8.2% [6.7–9.9] | 10.0% | 8.3% | 7.7% | 6.7% | 4.7% |
| proofbird, raw (min error prob 0.7) | 0.8% [0.5–1.5] | 0.3% | 0.7% | 1.0% | 1.3% | 3.7% |
| **proofbird as shipped (whitelist + guards)** | **0.8% [0.5–1.5]** | **0.3%** | 0.7% | 1.0% | 1.3% | 3.3% |
| Grammarly official | 11.8% [10.0–13.7] | 8.7% | 14.7% | 12.7% | 11.0% | 23.7% |
| Grammarly + guards | 9.2% [7.7–11.0] | 6.0% | 12.7% | 11.0% | 7.3% | 13.0% |
| Grammarly strict | 5.3% [4.2–6.8] | 3.7% | 7.3% | 5.3% | 5.0% | 12.3% |
| Grammarly strict + guards | 4.2% [3.2–5.5] | 2.3% | 6.0% | 4.7% | 3.7% | 7.3% |
| gotutiyan | 16.8% [14.8–19.1] | 11.7% | 23.7% | 14.0% | 18.0% | 25.3% |
| gotutiyan + guards | 13.9% [12.1–16.0] | 9.7% | 18.3% | 12.7% | 15.0% | 17.7% |
| **Product: rules + shipped model** | **3.2% [2.3–4.3]** | 1.0% | 7.7% | 1.3% | 2.7% | 14.7% |

Most rule changes in science and Reddit text are real issues, such as
sentence-initial lower case and repeated words. A few are acceptable style; see
the manual review below.

### Injected errors: fixed (collateral edits elsewhere)

| System | Agreement | Verb form | Noun number | Article | Spelling | Repeated | Confusable | **All (of 778)** |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Basic rules (this release) | 0 | 0 | 0 | 120 | 0 | 113 | 0 | **233** (27) |
| Spell-check | 0 | 0 | 6 | 0 | 110 | 0 | 0 | **116** (70) |
| proofbird raw | 98 | 0* | 49 | 119 | 0 | 59 | 115 | **440** (4) |
| **proofbird shipped** | 98 | 43 | 49 | 119 | 0 | 59 | 115 | **483** (4) |
| Grammarly | 95 | 111 | 49 | 105 | 36 | 22 | 62 | **480** (122) |
| Grammarly + guards | 94 | 111 | 49 | 105 | 0 | 22 | 62 | **443** (84) |
| Grammarly strict + guards | 83 | 110 | 44 | 77 | 0 | 2 | 53 | **369** (29) |
| gotutiyan | 97 | 111 | 48 | 106 | 35 | 44 | 65 | **506** (191) |
| gotutiyan + guards | 97 | 111 | 48 | 106 | 0 | 44 | 64 | **470** (136) |
| **Product: rules + shipped model** | 98 | 43 | 49 | 120 | 0 | 113 | 115 | **538** (29) |

\* proofbird detects 43 verb-form errors but proposes the progressive ("were
evaluating") where the text needs the passive ("were evaluated"). The shipped
checker offers the passive first, with the progressive as an alternative.

Spelling is 0 for every guarded system on purpose. GECToR spelling edits replace
one word with another and cannot be told apart from meaning changes. Dictionary
spell-checking flags medical terms and British spellings (10% of medical
sentences). Spelling stays with the rule checks and the optional AI
proofreading.

### JFLEG (learner English)

| System | Precision | Recall | F0.5 |
| --- | --- | --- | --- |
| Basic rules | 76.8 | 3.5 | 14.8 |
| Spell-check | 55.0 | 9.2 | 27.6 |
| proofbird raw | 63.8 | 7.1 | 24.5 |
| proofbird shipped | 54.8 | 3.6 | 14.3 |
| **Product: rules + shipped model** | 63.7 | 7.0 | 24.4 |
| Grammarly | 65.3 | 41.4 | 58.6 |
| Grammarly strict + guards | 79.2 | 14.9 | 42.5 |
| gotutiyan | 62.6 | 46.5 | 58.5 |

JFLEG rewards rewriting learner sentences, which Lexis deliberately does not do.
The shipped model leaves sentence-initial capitalisation to the rules (86 JFLEG
sentences start in lower case), which is why it scores lower alone than with
the rules.

## Manual review

- **proofbird on dev (19 edits).** About 9 were genuine errors. The rest were
  debatable noun-number changes and style. These are now guarded or shown as
  "Singular or plural?" suggestions instead of errors.
- **Grammarly strict + guards on top of proofbird (test).** The extra edits
  covered 53 edits on 49 of 1,200 sentences. Of the 45 reviewed:
  - about 25 were good fixes;
  - about 6 were optional style commas;
  - about 13 were wrong or debatable. Examples: "data are/were" → "is/was" (×4),
    tense changes, "in the z basis" → "on", headline tense, and
    "compare" → "comparing".

  As a second model, it would add about 25 good fixes per 1,200 sentences, plus
  about 19 changes that a careful writer could reject.

## Guards added from the dev split

Each guard below was added because of a real false correction on the dev split.
Its test is in `backend/tests/test_gector.py`.

- **Edit-kind whitelist.** Only these edits reach the user: agreement, article,
  verb form, singular/plural (as a suggestion), confusable pairs, prepositions
  (as a suggestion), punctuation, capitalisation, and deleting a repeated word.
  Content-word swaps, multi-word rewrites and contraction expansion are dropped.
- **Meaning check.** Each replacement also passes the existing `meaning_guard`:
  no change to numbers, negation, citations or protected terms.
- **Codes and numbers.** No edits to acronyms, codes or numbers ("rCBF",
  "PS800"). No article change before them.
- **Bundle guards.** Each of these is a common, correct construction:
  - collective nouns with plural verbs ("the team are");
  - "persons";
  - "data/media/criteria" with either verb number;
  - "too" at the end of a clause;
  - deleting "that" or "had" unless doubled.
- **Paragraph start.** No capitalisation edit at the start of a paragraph. In
  PDFs this is usually a page break inside a sentence.

The basic rules also stopped flagging "a/an" before acronyms ("a URL", "an MRI")
and capitalisation after "i.e." and "vs.". That is the 3.2% → 2.4% row above.

## Speed and size

- About 31–33 ms per sentence on 4 CPU cores with no other load. A
  250-sentence paper takes about 35 s on a busy machine. The whole document is
  batched in one pass before paragraphs are checked.
- The speed column in `results.md` was measured with several runs sharing the
  CPU, so use it only for comparison.
- The Docker image grows by 434 MB (fp32 ONNX).
- **int8 quantisation was tried and not shipped.** It is 109 MB and 3.6× faster.
  2,995 of 3,000 clean-sentence outputs were identical, but it fixed 465 rather
  than 472 injected errors.

## Limitations

- Injected errors sometimes produce valid sentences, for example "its" → "it's"
  can still read correctly. This undercounts recall for every system equally.
- The "clean" sets contain some real errors, mostly in Reddit and in MAGE
  science text. This overcounts false corrections equally.
- The AI reviewer that checks the model's suggestions in context (optional
  Sarvam proofreading) was not measured, because no API key was available.
  The numbers above are without it.
- English only. Lexis does no grammar correction for code, tables or
  references.

## Gramformer (checked 2026-12-03, not adopted)

Gramformer's corrector (`prithivida/grammar_error_correcter_v1`, a T5 model that rewrites
the whole sentence) was run through the same harness, with deterministic beam search
(5 beams) instead of its sampled beams so results repeat. Its edits were read off the
rewrite word by word, then the same guards applied.

| Test split | lexis-gector (shipped) | Gramformer | Gramformer + guards |
| --- | --- | --- | --- |
| Clean professional sentences changed (lower is better) | **0.8 %** [0.5–1.5] | 23.0 % [20.7–25.5] | 8.7 % [7.2–10.4] |
| Injected errors fixed exactly (of 778) | 483 | 642 | 451 |
| Collateral edits elsewhere | **4** | 187 | 53 |
| JFLEG learner English, F0.5 | 14.3 | **50.0** | 29.8 |
| Speed per sentence (CPU) | 84 ms | 543 ms | 543 ms |

It fixes much more learner English and spelling, but on the writing Lexis is for it
changes one sentence in four (one in eleven even with guards), including meaning
changes ("The committee are meeting today." → "The committee met today."). It is also
about 6× slower, and its model card says versions up to 1.0 are not for commercial use.
So it is not integrated; the rule "no rewrite just because another version reads
better" rules it out.
