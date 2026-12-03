"""Query Wikipedia + OpenAlex for each eval sentence (paced, resumable) and cache the candidate texts."""
import json, os, sys, time
import httpx
from app.services.citations import originality as O
S, which = sys.argv[1], sys.argv[2]; cache_path = f"{S}/orig/candidates_{which}.jsonl"
limit = int(sys.argv[3]) if len(sys.argv) > 3 else None


class Paced(O.PublishedText):
    def _get(self, url, params):
        for attempt in range(8):
            r = self.client.get(url, params=params)
            if r.status_code != 429:
                r.raise_for_status(); time.sleep(1.0 if "wikipedia" in url else 0.1); return r
            time.sleep(float(r.headers.get("Retry-After", "5")) + 1)
        r.raise_for_status()


done = set()
if os.path.exists(cache_path):
    done = {json.loads(l)["id"] for l in open(cache_path)}
pub = Paced()
rows = [json.loads(l) for l in open(f"{S}/orig/eval.jsonl")]
if limit:  # Wikipedia is slow from a shared IP: a balanced subsample, same for every run
    rows = [r for r in rows if r["label"] == "copied" and r["kind"] == "wikipedia"][:limit // 2] + \
           [r for r in rows if r["label"] == "original"][:limit // 2]
with open(cache_path, "a") as out:
    for r in rows:
        if r["id"] in done:
            continue
        t = time.time()
        search = pub.wikipedia if which == "wikipedia" else pub.openalex
        cands = search(O._phrase(r["text"]))
        out.write(json.dumps({"id": r["id"], "failed": sorted(pub.failed),
                              "candidates": [{"title": c.title, "url": c.url, "index": c.index, "text": c.text} for c in cands]}) + "\n")
        out.flush(); pub.failed.clear()
        print(r["id"], len(cands), f"{time.time()-t:.1f}s", flush=True)
