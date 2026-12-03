"""Self-retrieval check for the source finder: does a paper's own conclusion find that paper in the top 1/3/5?"""
import json, sys, time
from app.services.citations import sources as src
S, name = sys.argv[1], sys.argv[2]


class Index(src.ScholarlyIndex):
    def openalex(self, params):
        params = {**params, "select": params["select"] + ",ids"}
        r = self.client.get(src.OPENALEX_URL, params=params); r.raise_for_status()
        out = []
        for i in r.json().get("results", []):
            w = src._openalex_work(i); w.kind = ((i.get("ids") or {}).get("pmid") or "").rsplit("/", 1)[-1]; out.append(w)
        return out


idx = Index(); rows = json.load(open(f"{S}/cite/{name}.json"))
hits = {1: 0, 3: 0, 5: 0}; empty = 0; t0 = time.time(); n_sources = 0
for r in rows:
    res = src.find_sources(r["claim"], idx)
    ranked = [s["kind"] for s in res["sources"]]
    n_sources += len(ranked); empty += not ranked
    for k in hits:
        hits[k] += r["pmid"] in ranked[:k]
n = len(rows)
print(f"{name}: n={n}  source paper ranked top1 {hits[1]}  top3 {hits[3]}  top5 {hits[5]}  | no result {empty}"
      f"  | sources shown per claim {n_sources/n:.1f}  | {(time.time()-t0)/n:.2f}s/claim")
