"""Run one system over clean / synth / jfleg and save its edits: {id: [[start, end, replacement], ...]}."""
import json
import sys
import time
from pathlib import Path

S = Path(sys.argv[1])
system = sys.argv[2]
sys.path.insert(0, str(Path(__file__).parent))
EVAL = S / "gec" / "eval"
sets = {name: [json.loads(line) for line in open(EVAL / f"{name}.jsonl")] for name in ("clean", "synth", "jfleg")}
if "@strict" in system or "@test" in system:  # slow models: clean TEST split only (the split that is reported)
    sets["clean"] = [r for r in sets["clean"] if r["split"] == "test"]


def gector(tagger, verb_vocab, **kw):
    from gector_core import Gector
    g = Gector(tagger, verb_vocab, **kw)

    def run(texts):
        return [[[e.start, e.end, e.replacement] for e in edits] for edits in g.correct(texts)]
    return run


if system.startswith("proofbird"):
    from gector_core import OnnxTagger
    thr = float(system.split("@")[1]) if "@" in system else 0.7
    run = gector(OnnxTagger(S / "gec/proofbird"), S / "gec/proofbird/verb-form-vocab.txt", min_error_prob=thr)
elif system.startswith("gotutiyan"):
    from gotutiyan_tagger import TorchTagger
    run = gector(TorchTagger(S / "gec/gotutiyan-roberta", threads=2), S / "gec/grammarly/verb-form-vocab.txt",
                 min_error_prob=0.5, min_token_prob=0.0, keep_confidence=0.2, strip_terminator=False, batch_size=32)
elif system.startswith("grammarly"):
    from gotutiyan_tagger import GrammarlyTagger
    strict = "@strict" in system  # proofbird-style: 0.7 for the sentence and for each edit
    run = gector(GrammarlyTagger(S / "gec/grammarly/roberta_1_gectorv2.th", S / "gec/grammarly", S / "gec/gotutiyan-roberta", threads=2),
                 S / "gec/grammarly/verb-form-vocab.txt", min_error_prob=0.7 if strict else 0.5,
                 min_token_prob=0.7 if strict else 0.0, keep_confidence=0.2, strip_terminator=False, batch_size=32)
elif system.startswith("gramformer"):
    # Gramformer corrector (T5). Deterministic beam search instead of its sampled beams, for reproducibility.
    import torch
    from transformers import AutoTokenizer, T5Config, T5ForConditionalGeneration
    from seq2seq_edits import edits as seq_edits
    torch.set_num_threads(4)
    md = S / "gec/gramformer"
    tok = AutoTokenizer.from_pretrained(md)
    model = T5ForConditionalGeneration(T5Config.from_pretrained(md))
    state = torch.load(md / "pytorch_model.bin", map_location="cpu", weights_only=True)
    print("missing/unexpected:", model.load_state_dict(state, strict=False), flush=True)
    model.tie_weights()
    model.eval()

    def run(texts):
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        out = [None] * len(texts)
        for k in range(0, len(order), 16):
            idx = order[k:k + 16]
            enc = tok(["gec: " + texts[i] for i in idx], return_tensors="pt", padding=True, truncation=True, max_length=128)
            with torch.no_grad():
                gen = model.generate(**enc, num_beams=5, max_length=128, early_stopping=True)
            for i, g in zip(idx, tok.batch_decode(gen, skip_special_tokens=True)):
                out[i] = seq_edits(texts[i], g.strip())
        return out
elif system == "spell":
    import re
    from spellchecker import SpellChecker
    sp = SpellChecker(distance=1)
    W = re.compile(r"(?<![\w'’-])[a-z]{4,}(?![\w'’-])")  # lowercase words only: names, acronyms, terms in caps skipped

    def run(texts):
        out = []
        for t in texts:
            edits = []
            for m in W.finditer(t):
                w = m.group()
                if w in sp:
                    continue
                fix = sp.correction(w)
                if fix and fix != w:
                    edits.append([m.start(), m.end(), fix])
            out.append(edits)
        return out
elif system.startswith("lexis"):
    # The shipped engine: production GectorChecker (guards included) on top of the basic rules.
    from app.services.grammar.basic_rules import BasicRuleChecker
    from app.services.grammar.combined import CombinedChecker
    from app.services.grammar.gector import GectorChecker, GectorModel
    gec = GectorChecker(GectorModel(S / ("gec/proofbird-int8" if system.endswith("-int8") else "gec/proofbird")))
    only_gector = system.startswith("lexis-gector")
    chk = gec if only_gector else CombinedChecker(BasicRuleChecker(), gec)

    def run(texts):
        jobs = [{"index": i, "text": t} for i, t in enumerate(texts)]
        gec.prepare(jobs)
        return [[[i.offset, i.offset + i.length, i.replacements[0]] for i in chk.check(j["index"], j["text"])
                 if i.replacements and (i.severity == "error" or i.source == "gector")] for j in jobs]
elif system == "rules":
    from app.services.grammar.basic_rules import BasicRuleChecker
    chk = BasicRuleChecker()

    def run(texts):
        return [[[i.offset, i.offset + i.length, i.replacements[0]] for i in chk.check(0, t)
                 if i.replacements and i.severity == "error"] for t in texts]
else:
    raise SystemExit(f"unknown system {system}")

result, timing = {}, {}
for name, rows in sets.items():
    t = time.time()
    preds = run([r["text"] for r in rows])
    timing[name] = (time.time() - t) / len(rows)
    result[name] = {r["id"]: p for r, p in zip(rows, preds)}
    print(system, name, f"{timing[name]*1000:.1f} ms/sentence", flush=True)
(EVAL / "preds").mkdir(exist_ok=True)
json.dump({"system": system, "ms_per_sentence": {k: v * 1000 for k, v in timing.items()}, "preds": result},
          open(EVAL / "preds" / f"{system}.json", "w"))
