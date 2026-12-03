# Citation and originality evaluation — scripts and results

Full write-up: [docs/CITATION_EVALUATION.md](../../docs/CITATION_EVALUATION.md).

| Script | What it does |
| --- | --- |
| `eval_claims.py S dev|test` | Claim detection vs CiteWorth labels (precision, recall, by field and kind) |
| `eval_sources.py S name` | Self-retrieval: PubMedQA conclusion → is its own paper in the top 1/3/5? |
| `build_orig.py S backend_dir` | Builds the originality set (copied / lightly edited / unpublished sentences) |
| `run_orig.py S wikipedia|openalex [limit]` | Queries the indexes (paced, resumable) and caches candidate texts |
| `score_orig.py S split indexes runs shares` | Scores detection and false matches from the cache |

`S` is a working folder holding `cite/data/{dev,test}.jsonl` (CiteWorth), the PubMedQA
claims and `orig/`. Run with the backend on `PYTHONPATH`.

## Results (test splits)

- Claims: precision 70.7 % [69.2–72.3], recall 6.2 %, base rate 31.5 % (118,185 sentences).
- Sources: own paper first for 137/200 PubMedQA conclusions, in top 5 for 139, none shown for 33; 0.42 s/claim.
- Originality (10-word run, 40 % of sentence): copied abstracts 96.4 % (n = 56), copied
  Wikipedia 52.5 % (n = 40 subsample, 2016 text), lightly reworded 0 %, false matches on
  unpublished text 0.7 % (scholarly, n = 150) and 0 % (Wikipedia, n = 40).

CiteWorth is CC-BY-NC-4.0 and is used here for evaluation only; it is not part of the product.
