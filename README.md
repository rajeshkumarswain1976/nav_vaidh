# VAIDH — Evidence-Grounded Legal Intelligence Application

VAIDH is a two-page, matter-isolated legal intelligence workbench connected to the real frozen **`VAIDH_APP_DATA` v1.0.0** backend handoff package (`backend_data/VAIDH_APP_DATA/`).

## Application Structure (Exactly Two Main Pages)
1. **Welcome Page** — Editorial introduction, courthouse hero imagery, Scales of Justice crest (`assets/vaidh/vaidh_logo.svg`), three core capability summaries, evidence-first principles, and a single CTA to enter the workspace.
2. **Workspace Page** — One continuous vertically scrollable page with sticky header, active matter selector (`Client A`, `Client B`, `Public Library`), compact anchor navigation, and seven ordered sections:
   1. Workspace Overview
   2. Document Intelligence (original PDF preview, page prev/next, Hindi Contract Act p.2 OCR comparison flagged `Review required`, grouped NER entities with source links, duplicate aliases, `v1`/`v2` version switcher, optional Local/Jev triage)
   3. Legal Research (live pure-Python Okapi BM25 across all **9,401** indexed passages, exported `Q01–Q09` sparse/dense/hybrid results, Client A-isolated `Q10` reranked by `A_all_negatives`, supporting & opposing evidence, verified knowledge-graph edges)
   4. Evidence Review & Claim Verification (side-by-side Petition vs Response comparison, immutable `v1` vs active `v2`, missing petition payment date preserved as `"Not stated"` separate from invoice due date `15 March 2026`, all **9** claim checks with `C07–C09` in `Needs Review`)
   5. Meeting Intelligence & Minutes (Client A isolated 45-span transcript, all 12 roles, all 12 structured minutes sections including `Open questions`, inline click-to-highlight from minutes to transcript span, `"Not stated"` owners/deadlines, chronological revision/cancellation links)
   6. Evaluation & Dependability (real Task 11 reports, release gate, Retrieval Recall@5, Reranker A/B MRR@5, Claim metrics, Meeting Classifier per-class metrics, scoped Kaggle cache benchmark explicitly distinguished from local app latency, package validation notes)
   7. Sources & Audit Trail (paginated matter-scoped registry across `9,422` public + `124` Client A / `15` Client B records, exact immutable citation resolver, SHA-256 display, scoped JSON audit export)

## Quick Start (Zero Required Pip Installs)
```bash
python3 server.py --port 8080
```
Open `http://127.0.0.1:8080` (or `http://127.0.0.1:8080/#overview`).

`VAIDH_ARTIFACT_ROOT` automatically defaults to `backend_data/VAIDH_APP_DATA/` when present. Copy `.env.example` to `.env` to override settings.

## Backend Extraction & Integrity
- Original archive: `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0.zip` (`1,267,831,712` bytes, preserved untouched, gitignored).
- Extracted to: `backend_data/` (`123` files, `1,886,635,779` bytes uncompressed, gitignored).
- SHA-256 verification: `120 / 120` manifested files verified (`0` failed, `0` missing).
- Honest note: `PACKAGE_VALIDATION.json` confirms the original Task 12 freeze report / artifact manifest was not present in the archive; it is not fabricated.

## Optional Live Neural Models & Jev
- **Live neural inference** (`models/dense_e5`, `models/selected_reranker`, `models/meeting_classifier`): install optional packages listed in `requirements.txt` (`numpy`, `torch`, `transformers`, `safetensors`). Without them, live pure-Python BM25, graph traversal, PDF previews, and all verified exported `Q01–Q10` / claim / meeting outputs operate normally.
- **Optional Jev decision intelligence** (`decision/`): disabled by default (`JEV_ENABLED=false`). Deterministic local routing runs with zero external API keys, and private Client A/B full text is never sent externally by default.

## Tests
```bash
python3 -m unittest discover -s tests -v
```

## Documentation & Reports
- `VAIDH_BACKEND_ARTEFACT_INVENTORY.md`
- `VAIDH_BACKEND_INTEGRATION_REPORT.md`
- `VAIDH_COMPLETE_AUDIT_REPORT.md`
- `VAIDH_FINAL_QA_REPORT.md`
