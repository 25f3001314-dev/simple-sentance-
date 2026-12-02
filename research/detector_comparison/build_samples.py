"""Build a fixed evaluation sample file (JSONL). Run with backend venv."""
import csv, glob, json, random, re, sys
from pathlib import Path
S = Path(sys.argv[1]); REPO = Path(sys.argv[2]); PAPER = Path(sys.argv[3])
sys.path.insert(0, str(REPO / "backend"))
from app.services.documents.extraction import extract_text
from app.services.documents.segmentation import split_paragraphs, count_words
import pyarrow.parquet as pq  # noqa  (optional)
csv.field_size_limit(10**9)
rng = random.Random(13)
def clean(t): return re.sub(r"\s+", " ", t).strip()
def ok(t): return 80 <= len(t.split())
def cut(t, n=350): return " ".join(t.split()[:n])
out = []
def add(set_name, label, texts, n, flag=""):
    texts = [cut(clean(t)) for t in texts if ok(clean(t))]
    rng.shuffle(texts)
    for i, t in enumerate(texts[:n]):
        out.append({"id": f"{set_name}-{i}", "set": set_name, "label": label, "text": t, "flag": flag})
# MAGE test
mage = list(csv.DictReader(open(S / "data/mage_test.csv", encoding="utf-8-sig")))
sci_h = [r["text"] for r in mage if r["src"].startswith("sci_gen") and r["src"].endswith("_human")]
sci_m = [r["text"] for r in mage if r["src"].startswith("sci_gen") and not r["src"].endswith("_human")]
oth_h = [r["text"] for r in mage if not r["src"].startswith("sci_gen") and r["src"].endswith("_human")]
add("mage_sci_human", 0, sci_h, 150); add("mage_sci_ai", 1, sci_m, 150); add("mage_other_human", 0, oth_h, 150)
for name, f in (("mage_ood_gpt4", "test_ood_set_gpt.csv"), ("mage_ood_gpt4_para", "test_ood_set_gpt_para.csv")):
    p = glob.glob(str(S / f"hf/datasets--yaful--MAGE/snapshots/*/{f}"))[0]
    rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
    add(name + "_ai", 1, [r["text"] for r in rows if not r["src"].endswith("_human")], 150)
    if name == "mage_ood_gpt4":
        add(name + "_human", 0, [r["text"] for r in rows if r["src"].endswith("_human")], 150)
# PubMedQA abstracts (human, pre-LLM)
rows = pq.read_table(S / "data/pubmedqa.parquet").to_pylist()
add("pubmed_human", 0, [" ".join(r["context"]["contexts"]) + " " + r["long_answer"] for r in rows], 150)
# HC3 (flag: in Fakespot training data)
hc = []
for f in glob.glob(str(S / "hf/datasets--Hello-SimpleAI--HC3/snapshots/*/*.jsonl")):
    if f.endswith("all.jsonl"): continue
    hc += [json.loads(l) for l in open(f)]
add("hc3_human", 0, [a for r in hc for a in r["human_answers"]], 100, "in_fakespot_train")
add("hc3_chatgpt", 1, [a for r in hc for a in r["chatgpt_answers"]], 100, "in_fakespot_train")
# Modern AI medical text written by Claude in this session
add("claude_medical_ai", 1, json.loads((S / "data/claude_medical.json").read_text()), 100, "single_generator_small_n")
# Target documents (not used for any tuning): ~200-word windows of the body
def windows(path, skip_tail=0):
    r = extract_text(path.read_bytes(), "pdf", 300)
    ps = [p.text for p in split_paragraphs(r.pages)]
    if skip_tail: ps = ps[:-skip_tail]
    wins, cur = [], []
    for p in ps:
        cur.append(p)
        if count_words(" ".join(cur)) >= 180: wins.append(" ".join(cur)); cur = []
    if cur and count_words(" ".join(cur)) >= 60: wins.append(" ".join(cur))
    return wins
for i, w in enumerate(windows(PAPER, skip_tail=2)):
    out.append({"id": f"paper-{i}", "set": "doc_asthma_paper", "label": 1, "text": clean(w), "flag": "target_doc"})
for i, w in enumerate(windows(S / "AI-sample-essay.pdf")):
    out.append({"id": f"essay-{i}", "set": "doc_ai_sample_essay", "label": 1, "text": clean(w), "flag": "target_doc"})
with open(S / "eval/samples.jsonl", "w") as fh:
    for s in out: fh.write(json.dumps(s) + "\n")
import collections; print(collections.Counter(s["set"] for s in out))
