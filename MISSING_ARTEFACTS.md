# VAIDH — Missing Artefacts & Documented Gaps

**Final Package Status:** `PACKAGED_WITH_DOCUMENTED_LIMITATIONS`

This document transparently records every requested artefact that was **not** present in the project workspace (`<project-root>`) or extracted backend handoff bundle (`VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0.zip`). **No dummy checkpoints, synthetic freeze reports, or fabricated notebooks were created.**

## 1. Missing Checkpoints & Source Notebooks

| Requested Artefact | Expected Location / Reference | Status | Impact & Resolution Action |
| --- | --- | --- | --- |
| Alternative reranker checkpoint (`B_without_hard_negatives`) | `models/B_without_hard_negatives/` (recorded SHA-256 in manifest: `09c9a42dbb6f19deb564275c3adeba363b92ab5ed8157d66005eb5c2179d8648`) | **Missing weights** | Only the selected checkpoint `A_all_negatives` (`models/selected_reranker/`, SHA-256 `f03b27a445aace71861d795f03b8c6203b182bac5245d6722dc04c57a849ec72`) was exported in the handoff bundle. All logs, validation comparison CSV, public per-query CSV, and reproduction code (`notebookvaidh.ipynb` Cells 49–52) *are* included. Re-run Cells 49–51 on Kaggle/GPU to regenerate `B_without_hard_negatives` weights if needed. |
| `VAIDH_Tasks_9_10_Integrated_Corrected.ipynb` | Project root / Kaggle working dir | **Missing** | Only `notebookvaidh.ipynb` (Cells 1–53, 136 cells, 76/77 code cells with outputs) was present in the workspace. All exported Task 9/10 JSON/JSONL/CSV outputs *are* included under `backend_data/VAIDH_APP_DATA/` and `backend_data/task10_legal_orchestration/`. |
| `VAIDH_Tasks_11_12_Integrated_Notebook.ipynb` | Project root / Kaggle working dir | **Missing** | Same as above: exported Task 11 reports and acceptance matrix *are* included; add the original Tasks 4–12 `.ipynb` files when available from Kaggle. |
| Original Task 12 `artifact_manifest.json` & freeze report | Task 12 output directory | **Missing** | Confirmed missing in `PACKAGE_VALIDATION.json` (`original_artifact_manifest_found: false`, `original_task12_freeze_report_found: false`). A fresh SHA-256 manifest (`PACKAGE_MANIFEST_SHA256.json`) is generated for this submission ZIP. |
| Documented tie-break rationale for `A_all_negatives` vs `B_without_hard_negatives` | `reranker_final_report.json` / `reranker_checkpoint_manifest.json` | **Not documented in source logs** | Both configurations tied at `best_validation_mrr_at_5 = 1.0` at epoch 1 on the 3-question / 2-family validation set (`validation_configuration_comparison.csv`). No retrospective tie-break criterion has been invented. |

## 2. Intentionally Excluded Files (Security / Privacy / Packaging Hygiene)

| Excluded Item | Reason |
| --- | --- |
| `.env` | May contain local user API keys (`JEV_API_KEY`, `GROQ_API_KEY`). Replaced with placeholder-only `.env.example`. |
| `.git/`, `__pycache__/`, `.DS_Store` | VCS internals, bytecode caches, and macOS metadata. |
| `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0.zip`, `VAIDH_DATA_ONLY_FOR_RENDER.zip`, `VAIDH_ANTIGRAVITY_DESIGN_KIT.zip` | Redundant inner archives (their extracted, verified contents are packaged directly). |
| `task9_evidence_registry/registry/unified_evidence_registry.jsonl` | Combined unrestricted private audit copy — intentionally excluded from browser/app packaging per `APP_CONTRACT.json` privacy rule. Per-matter isolated registries (`shared_public/`, `matters/matter-a/`, `matters/matter-b/`) *are* included. |
| Pre-existing `notebook` paths referencing `/kaggle/...` | Preserved solely as historical provenance strings inside exported JSON/CSV/notebook metadata; zero runtime code depends on `/kaggle/` or `/Users/...` paths. |

## 3. Documented Data & Runtime Limitations

1. **Hindi Contract Act page 2 OCR:** Unaccepted OCR candidate (`ocr_confidence = 0.963`). Marked `Review required`; canonical native extraction is unchanged pending visual review.
2. **Claims C07–C09:** Retained as `Needs Review` (`C07` and `C09` report `source_record_not_found`; `C08` is accessible but beyond deterministic rule coverage).
3. **Graph path demonstration:** Q10 audit returned `paths: []` (no multi-hop seed paths verified); local traversal serves verified 1-hop evidence-backed edges only.
4. **Live neural inference on clean stdlib environment:** Loading `dense_e5`, `selected_reranker`, and `meeting_classifier` weights for live query/transcript inference requires installing optional packages (`numpy`, `torch`, `transformers`, `safetensors`, listed in `requirements.txt`) plus ≥2–4 GB RAM. Core pure-Python BM25, graph traversal, PDFs, OCR, NER, payments, claims, minutes, and exported `Q01–Q10` rankings run with zero pip installs.
