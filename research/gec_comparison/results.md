# GECToR comparison: raw results

Summary and decision: `docs/GRAMMAR_MODEL_EVALUATION.md`. Run on 2026-12-03, CPU only.

## Layout

All data and model files live in a scratch folder `$S` that is not committed:

- `$S/data/pubmedqa.parquet`: PubMedQA `pqa_labeled` (`qiaojin/PubMedQA`).
- `$S/data/mage_test.csv`: MAGE test set (`yaful/MAGE`).
- `$S/gec/jfleg/test.parquet`: JFLEG test (`jhu-clsp/jfleg` @ `8b9fb0e`). Licence CC BY-NC-SA, used for evaluation only.
- `$S/gec/proofbird/`: `proofbird/gector-bert-en` @ `1b999f2`, ONNX.
- `$S/gec/grammarly/`: `roberta_1_gectorv2.th` and its vocabulary files from Grammarly's public S3 bucket.
- `$S/gec/gotutiyan-roberta/`: `gotutiyan/gector-roberta-base-5k`.

Downloaded model code was never imported. `gector_core.py` and `gotutiyan_tagger.py` are our own re-implementations of the GECToR decoding.

## Scripts

| Script | What it does |
| --- | --- |
| `build_eval.py $S` | Builds the clean, synthetic and JFLEG sets in `$S/gec/eval/*.jsonl` (fixed seed). |
| `predict.py $S <system>` | Saves one system's edits to `$S/gec/eval/preds/<system>.json`. Systems:<br>`rules`, `spell`, `proofbird@0.7`, `grammarly`, `grammarly@strict`, `gotutiyan@test` (TEST split only), and `lexis-gector` / `lexis` (the production code: run with `PYTHONPATH=backend`). |
| `guard_filter.py $S <system>` | Applies the production edit whitelist and meaning guard to another system's edits and saves `<system>+guards`. |
| `score.py $S <system>...` | Prints the tables below. |
| `show_edits.py $S <system> [split]` | Lists edits on clean sentences for manual review. |

## Output of `score.py` (TEST split)

The speed column was measured while other runs shared the CPU, so use it only for comparison. Without other load, the shipped engine takes about 31–33 ms per sentence on 4 cores.

### All candidate systems

```
== Clean professional text (TEST split): share of sentences changed  [95% CI]  | edits/1k words
system                             ALL-pro            encyclopedia                 general                 medical                    news                 science
rules                3.2% [ 2.4- 4.4]  1.9   3.3% [ 1.8- 6.0]  1.6  11.7% [ 8.5-15.8]  6.9   2.0% [ 0.9- 4.3]  1.2   0.7% [ 0.2- 2.4]  0.3   7.0% [ 4.6-10.5]  4.0
spell                8.2% [ 6.7- 9.9]  4.2   6.7% [ 4.4-10.1]  2.9   4.7% [ 2.8- 7.7]  2.9  10.0% [ 7.1-13.9]  5.4   7.7% [ 5.2-11.2]  4.3   8.3% [ 5.7-12.0]  4.2
proofbird@0.7        0.8% [ 0.5- 1.5]  0.4   1.3% [ 0.5- 3.4]  0.6   3.7% [ 2.1- 6.4]  2.9   0.3% [ 0.1- 1.9]  0.2   1.0% [ 0.3- 2.9]  0.5   0.7% [ 0.2- 2.4]  0.3
lexis-gector         0.8% [ 0.5- 1.5]  0.4   1.3% [ 0.5- 3.4]  0.6   3.3% [ 1.8- 6.0]  2.5   0.3% [ 0.1- 1.9]  0.2   1.0% [ 0.3- 2.9]  0.5   0.7% [ 0.2- 2.4]  0.3
grammarly           11.8% [10.0-13.7]  6.2  11.0% [ 7.9-15.0]  5.4  23.7% [19.2-28.8] 18.6   8.7% [ 6.0-12.4]  4.5  12.7% [ 9.4-16.9]  7.1  14.7% [11.1-19.1]  7.6
grammarly+guards     9.2% [ 7.7-11.0]  4.7   7.3% [ 4.9-10.9]  3.6  13.0% [ 9.7-17.3] 10.0   6.0% [ 3.8- 9.3]  3.1  11.0% [ 7.9-15.0]  5.8  12.7% [ 9.4-16.9]  6.2
grammarly@strict     5.3% [ 4.2- 6.8]  2.6   5.0% [ 3.1- 8.1]  2.3  12.3% [ 9.1-16.5]  9.0   3.7% [ 2.1- 6.4]  1.7   5.3% [ 3.3- 8.5]  2.8   7.3% [ 4.9-10.9]  3.5
grammarly@strict+guards   4.2% [ 3.2- 5.5]  2.0   3.7% [ 2.1- 6.4]  1.7   7.3% [ 4.9-10.9]  5.2   2.3% [ 1.1- 4.7]  1.1   4.7% [ 2.8- 7.7]  2.5   6.0% [ 3.8- 9.3]  2.8
gotutiyan@test      16.8% [14.8-19.1]  9.6  18.0% [14.1-22.7] 10.2  25.3% [20.7-30.5] 21.8  11.7% [ 8.5-15.8]  7.1  14.0% [10.5-18.4]  8.6  23.7% [19.2-28.8] 12.2
gotutiyan@test+guards  13.9% [12.1-16.0]  7.4  15.0% [11.4-19.5]  7.8  17.7% [13.8-22.4] 13.4   9.7% [ 6.8-13.5]  5.2  12.7% [ 9.4-16.9]  7.3  18.3% [14.4-23.1]  9.0
== Injected errors: fixed exactly / detected  (collateral edits elsewhere)
system                     agreement         verb_form       noun_number           article          spelling          repeated        confusable               ALL
rules                0/0   of 120 ( 5)   0/0   of 120 ( 4)   0/0   of  58 ( 7) 120/120 of 120 ( 7)   0/1   of 120 ( 7) 113/113 of 120 ( 2)   0/0   of 120 ( 4) 233/234 of 778 (36)
spell                0/3   of 120 (10)   0/0   of 120 (14)   6/11  of  58 ( 7)   0/1   of 120 ( 9) 110/112 of 120 (11)   0/0   of 120 (10)   0/0   of 120 ( 9) 116/127 of 778 (70)
proofbird@0.7       98/98  of 120 ( 1)   0/43  of 120 ( 0)  49/49  of  58 ( 0) 119/119 of 120 ( 1)   0/0   of 120 ( 0)  59/59  of 120 ( 0) 115/115 of 120 ( 2) 440/483 of 778 ( 4)
lexis-gector        98/98  of 120 ( 1)  43/43  of 120 ( 0)  49/49  of  58 ( 0) 119/119 of 120 ( 1)   0/0   of 120 ( 0)  59/59  of 120 ( 0) 115/115 of 120 ( 2) 483/483 of 778 ( 4)
grammarly           95/98  of 120 (19) 111/112 of 120 (10)  49/50  of  58 (10) 105/108 of 120 (16)  36/40  of 120 (23)  22/24  of 120 (20)  62/84  of 120 (24) 480/516 of 778 (122)
grammarly+guards    94/96  of 120 ( 9) 111/112 of 120 ( 7)  49/49  of  58 ( 9) 105/108 of 120 (12)   0/0   of 120 (14)  22/23  of 120 (15)  62/63  of 120 (18) 443/451 of 778 (84)
grammarly@strict    83/83  of 120 (10) 110/110 of 120 ( 3)  44/45  of  58 ( 5)  77/79  of 120 ( 4)  26/28  of 120 ( 7)   2/3   of 120 ( 4)  53/63  of 120 (10) 395/411 of 778 (43)
grammarly@strict+guards  83/83  of 120 ( 5) 110/110 of 120 ( 2)  44/44  of  58 ( 4)  77/79  of 120 ( 2)   0/0   of 120 ( 5)   2/3   of 120 ( 3)  53/54  of 120 ( 8) 369/373 of 778 (29)
gotutiyan@test      97/101 of 120 (28) 111/114 of 120 (21)  48/50  of  58 (18) 106/111 of 120 (37)  35/42  of 120 (29)  44/49  of 120 (33)  65/86  of 120 (25) 506/553 of 778 (191)
gotutiyan@test+guards  97/99  of 120 (16) 111/112 of 120 (15)  48/48  of  58 (15) 106/109 of 120 (27)   0/1   of 120 (21)  44/44  of 120 (26)  64/66  of 120 (16) 470/479 of 778 (136)
== JFLEG test (learner English), word-level edits vs best of 4 references
rules              P  76.8  R   3.5  F0.5  14.8   speed 0.0 ms/sentence
spell              P  55.0  R   9.2  F0.5  27.6   speed 0.1 ms/sentence
proofbird@0.7      P  63.8  R   7.1  F0.5  24.5   speed 86.9 ms/sentence
lexis-gector       P  54.8  R   3.6  F0.5  14.3   speed 84.3 ms/sentence
grammarly          P  65.3  R  41.4  F0.5  58.6   speed 822.5 ms/sentence
grammarly+guards   P  76.8  R  21.4  F0.5  50.6   speed 822.5 ms/sentence
grammarly@strict   P  71.6  R  29.7  F0.5  55.8   speed 62.9 ms/sentence
grammarly@strict+guards P  79.2  R  14.9  F0.5  42.5   speed 62.9 ms/sentence
gotutiyan@test     P  62.6  R  46.5  F0.5  58.5   speed 65.0 ms/sentence
gotutiyan@test+guards P  74.4  R  25.4  F0.5  53.7   speed 65.0 ms/sentence
```

### Product: rules, model and both together

`lexis` is rules plus the shipped model, as in the app.

```
== Clean professional text (TEST split): share of sentences changed  [95% CI]  | edits/1k words
system                             ALL-pro            encyclopedia                 general                 medical                    news                 science
rules                3.2% [ 2.4- 4.4]  1.9   3.3% [ 1.8- 6.0]  1.6  11.7% [ 8.5-15.8]  6.9   2.0% [ 0.9- 4.3]  1.2   0.7% [ 0.2- 2.4]  0.3   7.0% [ 4.6-10.5]  4.0
lexis-gector         0.8% [ 0.5- 1.5]  0.4   1.3% [ 0.5- 3.4]  0.6   3.3% [ 1.8- 6.0]  2.5   0.3% [ 0.1- 1.9]  0.2   1.0% [ 0.3- 2.9]  0.5   0.7% [ 0.2- 2.4]  0.3
lexis                3.2% [ 2.3- 4.3]  1.8   2.7% [ 1.4- 5.2]  1.2  14.7% [11.1-19.1]  9.0   1.0% [ 0.3- 2.9]  0.8   1.3% [ 0.5- 3.4]  0.7   7.7% [ 5.2-11.2]  4.3
== Injected errors: fixed exactly / detected  (collateral edits elsewhere)
system                     agreement         verb_form       noun_number           article          spelling          repeated        confusable               ALL
rules                0/0   of 120 ( 5)   0/0   of 120 ( 4)   0/0   of  58 ( 7) 120/120 of 120 ( 7)   0/1   of 120 ( 7) 113/113 of 120 ( 2)   0/0   of 120 ( 4) 233/234 of 778 (36)
lexis-gector        98/98  of 120 ( 1)  43/43  of 120 ( 0)  49/49  of  58 ( 0) 119/119 of 120 ( 1)   0/0   of 120 ( 0)  59/59  of 120 ( 0) 115/115 of 120 ( 2) 483/483 of 778 ( 4)
lexis               98/98  of 120 ( 3)  43/43  of 120 ( 2)  49/49  of  58 ( 5) 120/120 of 120 ( 7)   0/0   of 120 ( 6) 113/113 of 120 ( 2) 115/115 of 120 ( 4) 538/538 of 778 (29)
== JFLEG test (learner English), word-level edits vs best of 4 references
rules              P  76.8  R   3.5  F0.5  14.8   speed 0.0 ms/sentence
lexis-gector       P  54.8  R   3.6  F0.5  14.3   speed 84.3 ms/sentence
lexis              P  63.7  R   7.0  F0.5  24.4   speed 33.3 ms/sentence
```

### Basic rules, before and after this release's false-positive fixes

`rules-0.5` is before the fixes; `rules` is after.

```
== Clean professional text (TEST split): share of sentences changed  [95% CI]  | edits/1k words
system                             ALL-pro            encyclopedia                 general                 medical                    news                 science
rules-0.5            3.2% [ 2.4- 4.4]  1.9   3.3% [ 1.8- 6.0]  1.6  11.7% [ 8.5-15.8]  6.9   2.0% [ 0.9- 4.3]  1.2   0.7% [ 0.2- 2.4]  0.3   7.0% [ 4.6-10.5]  4.0
rules                2.4% [ 1.7- 3.4]  1.5   1.7% [ 0.7- 3.8]  0.7  11.3% [ 8.2-15.4]  6.5   0.7% [ 0.2- 2.4]  0.6   0.3% [ 0.1- 1.9]  0.2   7.0% [ 4.6-10.5]  4.0
lexis                3.2% [ 2.3- 4.3]  1.8   2.7% [ 1.4- 5.2]  1.2  14.7% [11.1-19.1]  9.0   1.0% [ 0.3- 2.9]  0.8   1.3% [ 0.5- 3.4]  0.7   7.7% [ 5.2-11.2]  4.3
== Injected errors: fixed exactly / detected  (collateral edits elsewhere)
system                     agreement         verb_form       noun_number           article          spelling          repeated        confusable               ALL
rules-0.5            0/0   of 120 ( 5)   0/0   of 120 ( 4)   0/0   of  58 ( 7) 120/120 of 120 ( 7)   0/1   of 120 ( 7) 113/113 of 120 ( 2)   0/0   of 120 ( 4) 233/234 of 778 (36)
rules                0/0   of 120 ( 3)   0/0   of 120 ( 2)   0/0   of  58 ( 5) 120/120 of 120 ( 6)   0/0   of 120 ( 6) 113/113 of 120 ( 2)   0/0   of 120 ( 3) 233/233 of 778 (27)
lexis               98/98  of 120 ( 3)  43/43  of 120 ( 2)  49/49  of  58 ( 5) 120/120 of 120 ( 7)   0/0   of 120 ( 6) 113/113 of 120 ( 2) 115/115 of 120 ( 4) 538/538 of 778 (29)
== JFLEG test (learner English), word-level edits vs best of 4 references
rules-0.5          P  76.8  R   3.5  F0.5  14.8   speed 0.0 ms/sentence
rules              P  76.8  R   3.5  F0.5  14.8   speed 0.0 ms/sentence
lexis              P  63.7  R   7.0  F0.5  24.4   speed 33.3 ms/sentence
```

## Gramformer

Scores: `final_scores_gramformer.txt` (run `predict.py S gramformer@test`, then `guard_filter.py`, then `score.py`). Summary and decision in docs/GRAMMAR_MODEL_EVALUATION.md.
