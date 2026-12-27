# VAIDH — Backend Integration & Acceptance Report

**Date:** 2026-12-27  
**Application URL:** `http://127.0.0.1:8080/#overview` (live daemon running)  
**Artifact Root:** `backend_data/VAIDH_APP_DATA` (`VAIDH_ARTIFACT_ROOT`)  
**Archive Preserved:** `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0.zip` (`1,267,831,712` bytes, untouched, gitignored)  
**Extraction Integrity:** CRC PASS · `123` entries (`1,886,635,779` bytes uncompressed) · `120 / 120` SHA-256 hashes verified (`0` failed, `0` missing)  
**Original Task 12 Freeze Report / Artifact Manifest:** Not found in archive (confirmed in `PACKAGE_VALIDATION.json`; not fabricated).

---

## Integration Matrix (Found → Verified)

| Component | Found | Extracted | Loaded | Connected | Inference Executed | Source Verified | Interaction Tested | Still Incomplete |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `APP_CONTRACT.json` & Schemas | Yes | Yes | Yes | Yes | N/A | Yes | API | None |
| Shared Public Corpus (`244` docs + `4` PDFs) | Yes | Yes | Yes | Yes | N/A | Yes | API / unit | None |
| Public Evidence Registry (`9,422` rows) | Yes | Yes | Yes | Yes | N/A | Yes | API | None |
| Original Source PDFs (Public / A / B) | Yes | Yes | Yes | Yes (`/api/pdf/<id>`) | N/A | Yes (`200` / `403`) | API RBAC | Visual Chrome iframe click check blocked |
| Hindi Contract Act p.2 OCR Candidate | Yes | Yes | Yes | Yes (`Review required`) | Saved OCR (`0.963`) | Yes | API | Explicit human visual acceptance pending |
| Duplicate Detection (`duplicate_report.json`) | Yes | Yes | Yes | Yes (alias badge) | N/A | Yes | API | None |
| Named Entities (`entity_mentions.jsonl`) | Yes | Yes | Yes | Yes (grouped + source links) | Saved NER | Yes | API | None |
| BM25 Sparse Retrieval (`9,401` passages) | Yes | Yes | Yes (lazy) | Yes | **LIVE Okapi BM25** (`481.6 ms` cold) | Yes | API | None |
| Dense E5 (`models/dense_e5/`) | Yes | Yes | Weights verified | Exported `Q01–Q09` | **No** (ML pkgs missing) | Exported hits | API | Live encoding requires `torch`/`transformers`/`safetensors`/`numpy` |
| Hybrid + Reranker (`A_all_negatives`) | Yes | Yes | Weights verified | Exported `Q01–Q10` | **No** (ML pkgs missing) | Exported `Q10` | API | Live cross-encoder scoring requires optional ML stack |
| Knowledge Graph (`24` nodes, `52` edges) | Yes | Yes | Yes | Yes | **LIVE BFS traversal** (`8` edges verified) | Yes | API | Seed paths from Kaggle audit remain empty as documented |
| Client A Payments (`v1`/`v2`) & `9` Claims | Yes | Yes | Yes | Yes | Saved deterministic baseline | Yes | API | None |
| Client A Meeting (`45` spans, `12` roles, `12` actions) | Yes | Yes | Yes | Yes | Saved fine-tuned predictions | Yes | API | Live re-inference on new transcript requires optional ML stack |
| Task 11 Evaluation Reports | Yes | Yes | Yes | Yes | N/A | Yes | API | None |
| Client B Private Workspace (`15` rows, `2` PDFs) | Yes | Yes | Yes | Yes | N/A | Yes (`403` isolation) | API | None |
| Optional Jev Decision Module (`decision/`) | New | N/A | Yes | Yes (`/api/decision/evaluate`) | **LIVE local router** | N/A | API | Jev remote API disabled by default (`JEV_ENABLED=false`) |

---

## Verified Data Invariants & Privacy Results

- **Bundle startup load:** `264.33 ms` (`12 / 12` artefact groups connected).
- **Document counts:** `248` public docs (`244` corpus + `4` PDFs), `3` Client A private PDFs, `2` Client B private PDFs.
- **Registry totals:** `9,422` public · `9,546` authorized for Client A (`+124`) · `9,437` authorized for Client B (`+15`). Combined `task9_evidence_registry/registry/unified_evidence_registry.jsonl` is **never exposed**.
- **PDF RBAC:** Client A opens `matter-a-petition` (`200 application/pdf`, `278,601` bytes); Client B (`403`) and Public Library (`403`) are blocked.
- **Source RBAC:** Client B blocked from Client A source `SRC_4bc1de12ffd964530fb9` (`403`).
- **Q10 isolation:** Client A loads `3` supporting + `5` opposing/limiting passages; Client B receives `restricted_scope`.
- **Hindi Contract Act page 2:** `page_2_review_status == "Review required"`, alias `statute_contract_source_hi_duplicate.pdf`, OCR confidence `0.963`.
- **Client A Payment & Claim invariants:** Petition payment date `"Not stated"` (invoice due date `15 March 2026` kept separate), Response `v1` date `2026-03-28` (immutable, shows newer-version notice), Response `v2` date `2026-03-30` (active default), `9` claims loaded with `C07`, `C08`, `C09` all `"Needs Review"`.
- **Meeting Intelligence invariants:** Client A loads `45` spans, `12` roles, `12` actions, `11` decisions, `has_superseding_link: true`, absent owners/deadlines `"Not stated"`; Client B receives `restricted_scope`.
- **Evaluation:** Release gate `READY_WITH_DOCUMENTED_LIMITATIONS`; Kaggle cache benchmark (`5.041 s` → `0.00049 s`) explicitly labeled as a **Kaggle recorded benchmark**, not a local app speedup.

---

## Automated Tests & Measured Performance

- `python3 -m unittest discover -s tests -v`: **13 / 13 PASS** (`0.868 s`).
- Live real-data acceptance script (`http://127.0.0.1:8080`): **ALL CHECKS PASS** (status, overview, PDF RBAC, Hindi OCR, Jev local fallback, Q10/Q04/live BM25/graph/empty abstention, citation resolver, v1/v2 payments & C07–C09, meeting 45 spans/12 actions/12 roles, evaluation, sources pagination, static DOM ID & zero-inline-style check).
- Cold pure-Python Okapi BM25 query over `9,401` passages: **`481.6 ms`** (includes one-time lazy index load).
- Visual browser screenshot testing: **Not performed** (Chrome remote debugging `DevToolsActivePort` disabled in this environment).

---

## Optional API Credentials (None Required for Core Local Operation)

The entire integrated local application runs **without any API key**. Optional credentials are only needed if you choose to enable optional features:
1. **`JEV_API_KEY` + `JEV_ENDPOINT`** (with `JEV_ENABLED=true`) — only if you want remote Jev triage fusion in addition to the active deterministic local router.
2. **`HF_TOKEN`** — only if downloading a restricted model externally (all 3 handoff checkpoints are already extracted locally under `backend_data/VAIDH_APP_DATA/models/`).
3. **`LLM_API_KEY`** — not used; only needed if you separately approve an optional evidence-constrained LLM explanation layer later.
