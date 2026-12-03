"""Research-only reference: gotutiyan/gector-roberta-base-5k (non-commercial weights), loaded
with our own code (RoBERTa encoder + two linear heads) and decoded by gector_core."""
import json
from pathlib import Path

import numpy as np
import torch
from safetensors.torch import load_file
from transformers import AutoTokenizer, RobertaConfig, RobertaModel


class TorchTagger:
    needs_start_word = True

    def __init__(self, model_dir, threads=4):
        torch.set_num_threads(threads)
        d = Path(model_dir)
        cfg = json.loads((d / "config.json").read_text())
        self.labels = [cfg["id2label"][str(i)] for i in range(cfg["n_labels"] - 1)]  # drop <PAD>
        self.keep = self.labels.index("$KEEP")
        self.incorrect = cfg["d_label2id"]["$INCORRECT"]
        self.tok = AutoTokenizer.from_pretrained(str(d))
        state = load_file(str(d / "model.safetensors"))
        self.bert = RobertaModel(RobertaConfig.from_pretrained("roberta-base") if False else _cfg(state), add_pooling_layer=False)
        missing, unexpected = self.bert.load_state_dict({k[5:]: v for k, v in state.items() if k.startswith("bert.")}, strict=False)
        assert not [m for m in missing if "position_ids" not in m], missing
        self.label_proj = torch.nn.Linear(768, state["label_proj_layer.weight"].shape[0])
        self.label_proj.load_state_dict({"weight": state["label_proj_layer.weight"], "bias": state["label_proj_layer.bias"]})
        self.d_proj = torch.nn.Linear(768, 2)
        self.d_proj.load_state_dict({"weight": state["d_proj_layer.weight"], "bias": state["d_proj_layer.bias"]})
        self.bert.eval()

    @torch.inference_mode()
    def tag(self, batch, keep_confidence):
        enc = self.tok(batch, is_split_into_words=True, return_tensors="pt", padding=True, truncation=True, max_length=512)
        h = self.bert(input_ids=enc["input_ids"], attention_mask=enc["attention_mask"]).last_hidden_state
        probs = torch.softmax(self.label_proj(h), -1).numpy()
        probs[:, :, self.keep] += keep_confidence
        wrong = torch.softmax(self.d_proj(h), -1)[:, :, self.incorrect].numpy()
        out = []
        for b in range(len(batch)):
            rows, seen = [], set()
            for t, w in enumerate(enc.word_ids(b)):
                if w is None or w in seen:
                    continue
                seen.add(w)
                rows.append((probs[b, t], float(wrong[b, t])))
            out.append(rows)
        return out


def _cfg(state):
    c = RobertaConfig(vocab_size=state["bert.embeddings.word_embeddings.weight"].shape[0], max_position_embeddings=514,
                      type_vocab_size=1, layer_norm_eps=1e-5, pad_token_id=1, bos_token_id=0, eos_token_id=2)
    return c


class GrammarlyTagger(TorchTagger):
    """Official grammarly/gector roberta_1_gectorv2.th (AllenNLP state dict), same RoBERTa + two heads."""

    def __init__(self, weights, labels_dir, tokenizer_dir, threads=4):
        torch.set_num_threads(threads)
        sd = torch.load(weights, map_location="cpu", weights_only=True)
        pre = "text_field_embedder.token_embedder_bert.bert_model."
        enc = {k[len(pre):]: v for k, v in sd.items() if k.startswith(pre) and not k[len(pre):].startswith("pooler")}
        self.labels = Path(labels_dir, "labels.txt").read_text().split("\n")[:5002]
        d_tags = Path(labels_dir, "d_tags.txt").read_text().split("\n")
        self.keep = self.labels.index("$KEEP")
        self.incorrect = d_tags.index("INCORRECT")
        self.tok = AutoTokenizer.from_pretrained(str(tokenizer_dir))
        self.bert = RobertaModel(_cfg({"bert.embeddings.word_embeddings.weight": enc["embeddings.word_embeddings.weight"]}),
                                 add_pooling_layer=False)
        missing, _ = self.bert.load_state_dict(enc, strict=False)
        assert not [m for m in missing if "position_ids" not in m], missing
        w, b = sd["tag_labels_projection_layer._module.weight"], sd["tag_labels_projection_layer._module.bias"]
        self.label_proj = torch.nn.Linear(768, w.shape[0]); self.label_proj.load_state_dict({"weight": w, "bias": b})
        w, b = sd["tag_detect_projection_layer._module.weight"], sd["tag_detect_projection_layer._module.bias"]
        self.d_proj = torch.nn.Linear(768, w.shape[0]); self.d_proj.load_state_dict({"weight": w, "bias": b})
        self.bert.eval()
