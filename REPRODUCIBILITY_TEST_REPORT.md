# VAIDH — Fresh-Copy Reproducibility Test Report

**Test Environment:** Clean temporary extraction (`/tmp/vaidh_clean_repro/VAIDH_Applied_AI_Final_Submission`), zero `.env`, zero API keys, zero external pip installs (Python 3 stdlib only).  
**Live Deployment:** Frontend https://nav-vaidh-1.onrender.com · Backend API https://nav-vaidh.onrender.com/api/status  
**Overall Reproducibility Status:** `PACKAGED_WITH_DOCUMENTED_LIMITATIONS`

## 1. Test Results Matrix (18 Mandatory Items)

| # | Test Item | Status | Actual Result / Evidence |
| --- | --- | --- | --- |
| 1 | Dependency installation (core) | **Fully reproduced** | Zero pip installs required; stdlib-only boot succeeded. Optional ML stack (`torch`, `transformers`, `safetensors`, `numpy`) not installed in this environment. |
| 2 | Configuration loading | **Fully reproduced** | Auto-detected `backend_data/VAIDH_APP_DATA/`; `.env` absent; zero API keys required. |
| 3 | Backend startup | **Fully reproduced** | `python3 server.py --port 18091` booted cleanly; `/api/status` returned `200` (`12 / 12` artefact groups connected). |
| 4 | Frontend startup | **Fully reproduced** | `/`, `/styles.css`, `/app.js`, and `/assets/vaidh/vaidh_logo.svg` all returned HTTP `200`. |
| 5 | API connectivity | **Fully reproduced** | All tested `/api/*` endpoints returned valid JSON with HTTP `200` (or expected `403`). |
| 6 | Document inventory loading | **Fully reproduced** | Loaded `248` public docs (`244` corpus + `4` PDFs), `3` Client A PDFs, `2` Client B PDFs. |
| 7 | Evidence registry loading | **Fully reproduced** | Loaded `9,422` public, `124` Client A, `15` Client B registry entries (combined audit registry intentionally excluded). |
| 8 | Source citation resolution | **Fully reproduced** | Public and authorized Client A/B citations resolved with exact offsets/text; cross-matter `SRC_4bc1de12ffd964530fb9` returned `403`. |
| 9 | Document-version handling | **Fully reproduced** | Client A `v2` default (`2026-03-30`) and immutable `v1` (`2026-03-28`) with newer-version notice verified. |
| 10 | BM25 retrieval | **Fully reproduced** | Live pure-Python Okapi BM25 over `9,401` passages returned `10` ranked hits for `Section 74 liquidated damages` + `8` verified graph edges. |
| 11 | Dense retrieval | **Partially reproduced** | `dense_e5` checkpoint (`1.11 GB`) and `dense_embeddings.npy` are verified on disk; exported `Q01–Q09` dense hits served cleanly. **Live query encoding blocked** (optional `torch`/`transformers`/`safetensors`/`numpy` not installed). |
| 12 | Hybrid retrieval | **Partially reproduced** | Exported `Q01–Q09` hybrid results and `Q10` Client A hybrid+reranked results verified. **Live ad-hoc hybrid E5+BM25 RRF blocked** without optional ML stack. |
| 13 | Reranker loading & inference | **Blocked (live) / Reproduced (exported)** | `A_all_negatives` checkpoint (`473 MB`) verified on disk; exported `Q10` reranked pool verified. Live PyTorch inference blocked (ML stack absent). Alternative `B_without_hard_negatives` checkpoint weights missing from source handoff bundle. |
| 14 | Meeting classifier loading & inference | **Blocked (live) / Reproduced (exported)** | Fine-tuned MiniLM-L12 checkpoint (`138 MB`) verified on disk; `45` saved Client A spans + `12` roles + `12`-section minutes verified. Live re-inference on new transcripts blocked (ML stack absent). |
| 15 | Claim verification | **Fully reproduced** | All `9` claims (`C01–C09`) loaded verbatim (`3` Supported, `3` Unsupported, `3` Needs Review); petition date preserved as `"Not stated"`; `66.67%` accuracy, `0` false acceptances. |
| 16 | Client A / B data isolation | **Fully reproduced** | Client A opened `matter-a-petition` (`200`); Client B blocked (`403`); Client B blocked from Client A source (`403`), `Q10` (`restricted_scope`), and meeting (`restricted_scope`). |
| 17 | Automated test suite | **Fully reproduced** | `python3 -m unittest discover -s tests -v` executed inside clean extraction: **13 / 13 PASS**. |
| 18 | Evaluation reports & Jev offline check | **Fully reproduced** | Exported Task 11 reports, Cell 48 report, and metrics served verbatim; Jev disabled/offline triage returned `mode: "local_only"` without API key. Re-running full notebook training requires GPU + Kaggle pack + optional ML packages. |

## 2. Archive Integrity Verification
- **ZIP CRC integrity (`zipfile.testzip()`):** PASS (`0` corrupt entries).
- **Manifest SHA-256 check:** `161 / 161` pre-report files matched `PACKAGE_MANIFEST_SHA256.json` byte-for-byte.
- **Privacy & hygiene check:** `.env` absent, `unified_evidence_registry.jsonl` absent, unsafe path traversal entries absent, `reports/TECHNICAL_REPORT.pdf` confirmed present (**exact 2 pages**).
- **Visual browser click/screenshot test:** Not performed (Chrome remote debugging `DevToolsActivePort` disabled in this environment).
