# Research notes

Environment checked on 2026-12-02 (dev container): 4 CPU, 15 GB RAM, no GPU,
Python 3.13, Node 22, Java available, Docker available. GitHub reachable;
huggingface.co **not** reachable from this container (needed for model weights).

## Grammar
| Project | Licence | Fit | Decision |
| --- | --- | --- | --- |
| LanguageTool | LGPL-2.1+ | Mature rule engine, HTTP server | **Primary engine**, run as separate service |
| Harper | Apache-2.0 | Fast, offline, Rust | Candidate for a lightweight second engine |
| GECToR | Apache-2.0 | Strong GEC, but old allennlp/torch stack | Later; consider maintained re-implementations |
| CoEdIT | model licence per HF card | Rewriting; large models need GPU | Optional, later |
| Gramformer | MIT | Unmaintained | Not used |

## AI-content detection
| Method | Licence | Needs | Notes |
| --- | --- | --- | --- |
| Fast-DetectGPT | MIT | 1–2 causal LMs | Zero-shot, fast; first candidate |
| Binoculars | BSD-3 | 2 related LMs | Strong zero-shot; heavier |
| RADAR | see repo | Trained classifier | Paraphrase-robust research |
| Ghostbuster | see repo | Sends text to OpenAI API | **Rejected** — privacy |

RAID (ACL 2024) shows detectors degrade under paraphrasing and on unseen
generators; we must evaluate on edited text and report false positives on
human academic writing explicitly.
