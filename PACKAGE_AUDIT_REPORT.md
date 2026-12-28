# VAIDH — Final Submission Package Audit Report

**Release Status:** **`PACKAGED_WITH_DOCUMENTED_LIMITATIONS`**  
**Generated:** 2026-12-28  
**Live Frontend Web App:** https://nav-vaidh-1.onrender.com (`#overview`, `#documents`, `#research`, `#evidence`, `#meetings`, `#evaluation`, `#sources`)  
**Live Backend API / Health Check:** https://nav-vaidh.onrender.com/api/status  
**GitHub Repository:** https://github.com/rajeshkumarswain1976/nav_vaidh  
**Compact Submission ZIP (Recommended for Upload):** `/Users/rajeshkumarswain/Desktop/vaidh/VAIDH_Applied_AI_Final_Submission_Compact.zip` (`24,905,175` bytes / **`23.75 MB`**, `157` entries, SHA-256 `be63d0ad5ef329d28cfb40c860d116309eeed99a3afdb4c5cdccb6ba7f8b067d`, CRC **PASS**)  
**Full Archive (With `1.7 GB` Weights):** `/Users/rajeshkumarswain/Desktop/vaidh/VAIDH_Applied_AI_Final_Submission_Updated.zip` (`1,778,953,571` bytes / `1,696.54 MB`, `163` entries, SHA-256 `dd0a0dc39fff09d97fa59470a5c6f29c564785c1050157144f044385b2ae7edb`, CRC **PASS**)  
**Original Base ZIP:** `/Users/rajeshkumarswain/Desktop/vaidh/VAIDH_Applied_AI_Final_Submission.zip` (`1,778,950,189` bytes / `1,696.54 MB`, `163` entries, SHA-256 `e4d5b271c0f249db8d1e6ac43316ee5688fb57b7a5480a15ae0810e8fc5afb9a`, CRC **PASS**)

---

## 1. What the ZIP Contains (Directory Purpose Map)

| Path Inside ZIP | Purpose |
| --- | --- |
| `server.py`, `backend/` | Unified Python 3 stdlib HTTP server, config with zero-restart `.env` reload, matter RBAC, `HandoffBundle` loader, live Okapi BM25 + BFS knowledge graph, service façade, optional Groq client |
| `decision/` | Optional Jev decision-intelligence module (`jev_client.py`, `local_router.py`, `decision_fusion.py`, `decision_schemas.py`), disabled/auto-optional with deterministic local fallback |
| `web/`, `assets/vaidh/` | Exact 2-page / 7-section editorial web UI (`Welcome` + continuous `Workspace`), Scales of Justice SVG logo, 8 preserved design kit JPG assets |
| `tests/test_vaidh.py` | 13 automated unit, security, isolation, HTTP, CSP, and regression tests |
| `notebookvaidh.ipynb` | Authoritative Kaggle implementation notebook (Cells 1–53, 136 cells, 76/77 code cells with outputs preserved) |
| `reports/TECHNICAL_REPORT.pdf` | Exact **2-page** academic technical report with vector SVG architecture diagram and verbatim measured tables (`642,099` bytes) |
| `backend_data/VAIDH_APP_DATA/` | Complete frozen application bundle: `APP_CONTRACT.json`, schemas, 244 public docs, 9,401 passages, BM25 tokens + pickle, dense index `.npy`, 24-node/52-edge graph, PDFs, OCR review, NER, isolated registries (public / Client A / Client B), payment comparison (`v1`/`v2`), 9 claims (`C01–C09`), Client A 45-span meeting transcript + 12-section minutes, all Task 11 evaluation reports, training logs & `checked_reranker_pairs.csv` (80 reviewed pairs), and **3 local model checkpoints** |
| `backend_data/task10_legal_orchestration/`, `task11_regression_audit/`, `verification_reports/`, `task9_evidence_registry/reports/` | Supporting audit/regression reports (combined `unified_evidence_registry.jsonl` intentionally excluded!) |
| `README.md` | Complete 30-section setup, architecture, reproduction, and troubleshooting guide |
| `MISSING_ARTEFACTS.md` | Transparent record of missing weights, notebooks, freeze report, and tie-break rationale |
| `REPRODUCIBILITY_TEST_REPORT.md` | Actual clean-copy `/tmp/vaidh_clean_repro` extraction and 18-item test results |
| `PACKAGE_MANIFEST_SHA256.json` | Per-file SHA-256 checksums and sizes for all 162 manifested entries |
| `.env.example`, `requirements.txt`, `.gitignore`, `LICENSE` | Placeholder-only config template, dependency specification, VCS hygiene, license |

---

## 2. Models, Checkpoints, Notebook & Evaluation Results Included

- **Included Model Checkpoints (3 / 4 referenced):**
  1. `models/dense_e5/` — `intfloat/multilingual-e5-base` (`1.11 GB`, safetensors)
  2. `models/selected_reranker/` — **`A_all_negatives`** (`473 MB`, SHA-256 `f03b27a445aace71861d795f03b8c6203b182bac5245d6722dc04c57a849ec72`)
  3. `models/meeting_classifier/` — fine-tuned 12-role `microsoft/MiniLM-L12-H384-uncased` (`138 MB`)
- **Missing Checkpoint (disclosed, not fabricated):**
  - `B_without_hard_negatives` weights (SHA-256 `09c9a42dbb6f19deb564275c3adeba363b92ab5ed8157d66005eb5c2179d8648` recorded in manifest; weights absent from handoff bundle).
- **Notebook Included:** `notebookvaidh.ipynb` (Cells 1–53, 76/77 code cells with outputs). *Missing:* Tasks 9–12 notebooks (`VAIDH_Tasks_9_10_Integrated_Corrected.ipynb`, `VAIDH_Tasks_11_12_Integrated_Notebook.ipynb`).
- **Evaluation Results Included Verbatim:**
  - Retrieval Recall@5 (`n=10`): sparse `1.0`, dense `1.0`, hybrid `1.0`.
  - Reranker validation (`n=3`, 2 families): **both A and B tied at `1.0` MRR@5 (epoch 1)**; no explicit tie-break rule documented in source manifests.
  - Reranker public (`n=10`, fixed top-20 Hybrid pool): Hybrid baseline `0.7583`, A `0.8500`, B `0.9000`.
  - Meeting classifier (`public_eval`, `n=337` spans): initial random-head macro-F1 `0.0245` → fine-tuned **`0.8072`** (acc `0.7774`).
  - Claim verification (`9` cases): **`66.67%` (`6/9`)**, `0` false acceptances, `3` Supported, `3` Unsupported, `3` Needs Review (`C07–C09`).
  - Cell 48 pair validation (`80` reviewed pairs, `27` pos / `53` neg, `0` family overlap) clearly separated from `C01–C09` claim verification.

---

## 3. Clean-Copy Reproducibility & Security Audit

- **Tested from clean `/tmp/vaidh_clean_repro` extraction (zero `.env`, zero API keys, zero pip installs):**
  - ZIP CRC: **PASS** · Pre-report manifest check: **`161 / 161` SHA-256 PASS**.
  - `python3 -m unittest discover -s tests -v`: **`13 / 13` PASS**.
  - Fresh server boot (`port 18091`): **`12 / 12` artefact groups connected**, `/`, `/styles.css`, `/app.js`, `/assets/vaidh/vaidh_logo.svg` all HTTP `200`.
  - Live Okapi BM25 (`9,401` passages): **`10` ranked hits** + **`8` verified graph edges**.
  - PDF & source RBAC: Client A opens `petition.pdf` (`200`); Client B blocked (`403`); cross-matter source blocked (`403`); `Q10` and Client A meeting return `restricted_scope` for Client B.
  - Jev disabled / offline fallback: `mode: "local_only"`, zero API keys required.
- **Security & Privacy Audit:**
  - `.env` excluded (**0 secrets leaked**).
  - Secret regex scan across 22 source/config/doc files: **0 API keys/tokens/private keys**.
  - Combined `unified_evidence_registry.jsonl` excluded from ZIP.
  - Personal `/Users/rajeshkumarswain` paths sanitized to `<project-root>` inside packaged docs.
  - Client A/B sample workspaces isolated on backend; zero real confidential user data present.

---

## 4. Not Yet Reproducible / Missing

1. **Live neural inference** on `dense_e5`, `selected_reranker`, and `meeting_classifier` requires installing optional ML stack (`torch`, `transformers`, `safetensors`, `numpy`) and ≥2–4 GB RAM (blocked in stdlib-only test env).
2. **`B_without_hard_negatives` checkpoint weights** missing from source handoff bundle (re-run `notebookvaidh.ipynb` Cells 49–51 on GPU to regenerate).
3. **Tasks 9–12 source notebooks** (`VAIDH_Tasks_9_10_Integrated_Corrected.ipynb`, `VAIDH_Tasks_11_12_Integrated_Notebook.ipynb`) missing from workspace.
4. **Original Task 12 freeze report & artifact manifest** confirmed absent in `PACKAGE_VALIDATION.json`.
5. **Visual Chrome screenshot pass** not executed (Chrome remote debugging `DevToolsActivePort` disabled).

---

## 5. Submission Requirements Checklist

- [x] `VAIDH_Applied_AI_Final_Submission.zip` generated & CRC-verified (`1,696.54 MB`)
- [x] Complete runnable backend, frontend, `decision/`, `assets/vaidh/`, `tests/` included
- [x] Authoritative available notebook (`notebookvaidh.ipynb`, Cells 1–53) included
- [x] Selected reranker (`A_all_negatives`), dense E5, and 12-role meeting classifier checkpoints included
- [x] All `80` checked reranker pairs + Cell 48 validation report included (clearly separated from `C01–C09`)
- [x] Alternative reranker (`B_without_hard_negatives`) weights absence transparently disclosed (`MISSING_ARTEFACTS.md`)
- [x] `reports/TECHNICAL_REPORT.pdf` included inside ZIP (**exact 2 pages**)
- [x] Complete 30-section `README.md` inside ZIP
- [x] `PACKAGE_MANIFEST_SHA256.json` inside ZIP
- [x] `REPRODUCIBILITY_TEST_REPORT.md` inside ZIP (tested from clean `/tmp` copy)
- [x] `PACKAGE_AUDIT_REPORT.md` generated outside ZIP
- [x] Zero API keys, zero `.env`, zero combined unrestricted audit registry, zero Render changes made
- [x] Original notebooks, checkpoints, and source artefacts untouched

**Final Status:** **`PACKAGED_WITH_DOCUMENTED_LIMITATIONS`**
