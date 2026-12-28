# VAIDH — Backend Verification Report

**Runtime root:** `backend_data/VAIDH_APP_DATA/`  
**Python stack:** Python 3.13 standard library (`server.py`, `backend/`, `decision/`) — zero required pip installs, no GPU required  
**ML runtime status:** `neural_inference_ready: false` (`numpy`, `torch`, `transformers`, `safetensors`, `rank_bm25`, `networkx`, `fitz` not installed)

## 1. Live vs Precomputed Runtime Distinction

| Component | Mode in Current Deployment | Status | Evidence |
|---|---|---|---|
| Okapi BM25 lexical search (`PurePythonBM25Index`) | **LIVE** (in-memory stdlib Python) | **PASS** | `9,401` passages indexed; free-text query returns `10` hits |
| Evidence Knowledge Graph traversal (`EvidenceKnowledgeGraph`) | **LIVE** depth-1 traversal + exported `Q01` 2-hop audit | **PASS** | `18` nodes, `38` edges (`8` adjacency keys); `Q01` returns `verified_query_seeded_path` |
| Binary PDF streaming (`/api/pdf/<id>`) | **LIVE** | **PASS** | `9/9` PDFs on disk; public, Client A, and Client B PDFs streamed as `application/pdf` (`%PDF` header) |
| Evidence citation & source resolver | **LIVE** | **PASS** | `9,422` public (`28,232` keyed), `124` Client A, `15` Client B; `SRC_0a3e4a18fc4679a06ecf` resolved |
| Matter isolation (`MatterAccessError` → HTTP 403) | **LIVE** | **PASS** | Bidirectional `A<->B` and `public` checks blocked |
| Scoped audit export (`/api/export/audit`) | **LIVE** (in-memory ring buffer, max 250 events, resets on restart) | **PASS** | Client A export returned `51,104` bytes JSON |
| Local decision router (`/api/decision/evaluate`) | **LIVE** (safe local fallback when Jev unconfigured) | **PASS** | Bug fixed in `decision/jev_client.py` (see Section 4) |
| Optional Jev HTTP integration | **NOT TESTED** (external credentials) | **NOT TESTED** | `.env` contains placeholder endpoint; `jev_mode: awaiting_api_key` after fix |
| Optional Groq LLM explanation (`/api/explain`) | **NOT TESTED** (live external call not run in this audit) | **NOT TESTED** | Configured flag shown in `/api/status`; optional, never overrides citations |
| Dense E5 (`intfloat/multilingual-e5-base`) | **PRECOMPUTED / EXPORTED** | **PASS** (exported) | Weights excluded from `v1.1.0`; **no live neural re-encoding** |
| Cross-encoder reranker (`A_all_negatives` / `B`) | **PRECOMPUTED / EXPORTED** | **PASS** (exported) | Weights excluded from `v1.1.0`; **no live neural reranking** |
| 12-role Meeting classifier (`microsoft/MiniLM-L12-H384-uncased`) | **PRECOMPUTED / EXPORTED** | **PASS** (exported) | Weights excluded from `v1.1.0`; `45` exported spans loaded; **no live inference** |
| Document upload (`POST /api/upload`) | **Not implemented** | **NOT TESTED** | HTTP `501` confirmed |

## 2. `HandoffBundle` Verified Loaded Counts

Measured directly via `HandoffBundle(Path('backend_data/VAIDH_APP_DATA').resolve())`:

| Metric / Collection | Verified Count | Load Status |
|---|---:|---|
| Startup load time (`HandoffBundle` / full `VaidhService`) | `222.7 ms` / `325.59 ms` | **PASS** |
| Connected artifacts (`artifact_status`) | `9 / 12` *(3 neural checkpoints intentionally excluded)* | **PASS** (`live_handoff_bundle`) |
| `public_docs` | `244` (`248` total authorized docs including PDF-page rows) | **PASS** |
| `passages_by_id` | `9,401` | **PASS** |
| `public_registry` / `public_registry_by_id` | `9,422` / `28,232` | **PASS** |
| `matter_a_registry` / `matter_a_registry_by_id` | `124` / `136` | **PASS** |
| `matter_b_registry` / `matter_b_registry_by_id` | `15` / `19` | **PASS** |
| `pdf_paths` | `9` | **PASS** |
| `public_queries` / `public_query_results` | `9` / `27` | **PASS** |
| `graph` | `18` nodes, `38` edges | **PASS** |
| `matter_a_claims` | `9` (`supported: 3`, `unsupported: 3`, `needs review: 3`) | **PASS** |
| `matter_a_meeting_roles` / `matter_a_meeting_text` | `45` spans / `4,025` chars | **PASS** |
| `matter_a_minutes` | `8` top-level keys (`9` action items) | **PASS** |
| `hindi_native_text` / `hindi_ocr_candidate_text` | `3,182` chars / `2,782` chars | **PASS** |
| `reports` | `21` report entries loaded | **PASS** |

## 3. Verified Domain & Research Invariants

- **Graph path audit (`shared_public/data/graph_path_audit.json`):**
  - `status`: `"verified_query_seeded_path"`
  - `query_seeded_path_found`: `true`, `global_source_backed_path_found`: `false`
  - `verified_path`: `["doc:sc-2438a5933b0f5db1", "law:indian_contract_act_1872:section:74", "doc:statute-contract-extract"]` (`2` verified edges; `doc:sc-2438a5933b0f5db1` → `section:74` supported by `sc-2438a5933b0f5db1::P00067`)
  - `Q10` returns `graph.status = "no_verified_path"` (not fabricated).
- **Payment comparison (`matters/matter-a/data/current_payment_status.json`):**
  - `active_reply_version`: `"v2"` (`reply_amount_paid_inr: 480000`, `reply_payment_date: "2026-03-30"`; historical `v1` still resolvable)
  - `petition_amount_paid_inr`: `80000`, `petition_payment_date`: `null` (`"explicitly_missing"`)
  - Evidence (`SRC_4bc1de12ffd964530fb9`): `"The\npetition does not state the date of the INR 80,000 receipt."`
- **Claim verification (`matters/matter-a/data/claim_metrics.json`):**
  - `cases`: `9`, `accuracy`: `0.6666666666666666` (`66.67%`), `false_acceptances`: `0`, `false_acceptance_rate`: `0.0`
  - `decision_counts`: `supported: 3`, `unsupported: 3`, `needs review: 3` (`C07`, `C08`, `C09`)
  - `C07` verbatim rationale preserves `source_record_not_found` (`source_found_and_resolved: false`) and does NOT rewrite it as a confirmed cross-matter block.
- **Reranker pair validation (Cell 48, distinct from claim checks):**
  - `checked_pair_rows`: `80` (`27` positive, `53` negative), `training_validation_family_overlap`: `false`, `public_eval_documents_in_pairs`: `0`.
- **Meeting classifier report (`microsoft/MiniLM-L12-H384-uncased`):**
  - Splits: `80` train (`3,893` spans), `10` dev (`316` spans), `10` public eval (`337` spans); `client_a_meeting_excluded_from_training: true`
  - `selected_epoch_by_dev_macro_f1`: `5` (`best_dev_macro_f1: 0.8302870290563108`)
  - Initial public eval: `accuracy: 0.17210682492581603`, `macro_f1: 0.024472573839662448`
  - Fine-tuned public eval: `accuracy: 0.7922848664688428`, `macro_f1: 0.8083401509228688`
- **Provenance metadata note:** `hindi_page2_review.native_text_path`, `ocr_text_path`, and `render_path` retain historical `/kaggle/working/vaidh/...` provenance strings inside the JSON record; the local loader does NOT open those Kaggle paths (it loads bundled texts from `backend_data/VAIDH_APP_DATA/shared_public/data/`).

## 4. Defect Found & Fixed During Verification

- **File:** [decision/jev_client.py](file:///Users/rajeshkumarswain/Desktop/vaidh/decision/jev_client.py)
- **Root cause:** Placeholder strings (`PASTE_YOUR_JEV_ENDPOINT_URL_HERE`) passed `bool(endpoint)` so `JevClient.status()` falsely reported `"active"` and `urllib.request.Request(c["endpoint"], ...)` sat outside the `try/except`, raising `ValueError: unknown url type` (HTTP `400`) on `GET /api/decision/evaluate`.
- **Fix:** Validate `http://`/`https://` scheme and reject `PASTE_YOUR_*` placeholders in `_creds()`; move `Request(...)` construction inside `try ... except`.
- **Verification:** `jev_status.mode` now honestly reports `"awaiting_api_key"` and `GET /api/decision/evaluate?matter=public&document_id=statute-contract-source-hi` returns HTTP `200` with safe local fallback.

## 5. Automated Test Runs

- `python3 -m unittest discover -s tests -v` → **PASS** (`Ran 13 tests in 0.923s — OK`)
- `node --check web/app.js` → **PASS**
- Live HTTP test suite (`verify_http_v110.py` on `http://127.0.0.1:18123`) → **PASS** (`44/44 PASS, 0 FAIL`)
