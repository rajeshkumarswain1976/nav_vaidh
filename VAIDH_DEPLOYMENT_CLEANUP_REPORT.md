# VAIDH — Deployment Cleanup Report (Master Handoff 02)

**Principle:** Remove only verified superseded duplicates. Do **not** delete unique archival model/research backups before the live Render backend finishes deploying and passes v1.1.0 production checks.

## 1. Completed Workspace Cleanups (Prior Rounds)

| Old Path | Size | Referenced? | v1.1.0 Replacement | Deleted? | Reason | Original Research Copy Preserved? |
|---|---:|:---:|---|:---:|---|---|
| `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0.zip` | `1,267,831,712` B (`1.18 GiB`) | No | `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip` | **Yes** | Superseded Dec 27 archive; unique Hindi `.txt` SHA-256 verified identical in `backend_data/` | Yes (`(1).zip` + `backend_data/`) |
| `VAIDH_Applied_AI_Final_Submission.zip` | `1,778,950,189` B (`1.66 GiB`) | No | `VAIDH_Applied_AI_Final_Submission_Updated.zip` | **Yes** | Superseded duplicate (`163` paths, `6` outdated files) | Yes (`_Updated.zip`) |
| `VAIDH_Applied_AI_Final_Submission/` | `1.74 GiB` | No | `VAIDH_Applied_AI_Final_Submission_Updated.zip` | **Yes** | Stale unpacked duplicate (`6` outdated files) | Yes (`_Updated.zip`) |
| `VAIDH_API_CONNECTION_MATRIX.md`, `VAIDH_DEVELOPMENT_QA_REPORT.md`, `VAIDH_IMPLEMENTATION_GAP_REPORT.md`, `VAIDH_INTEGRATION_STATUS.md` | `14,162` B | No | Master Handoff 01/02 final reports | **Yes** | Superseded drafts | N/A |
| `__pycache__/`, `.DS_Store` | `~30 KiB` | No | Regenerable | **Yes** | Cache / OS metadata | N/A |
| `VAIDH_DATA_ONLY_FOR_RENDER.zip` *(removed in commit `995029d`)* | `15,623,152` B | Only in `README.md` lines `146,160,188` | `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip` | **Yes** (git commit `995029d`) | Superseded old Render bundle | Yes (git history) |

## 2. Three Excluded Legacy Neural Model Checkpoint Groups

Confirmed via `backend/handoff_store.py` and filesystem scan: **zero** checkpoint files exist under `backend_data/VAIDH_APP_DATA/`, and **none** are imported or deployed in the Render runtime:

| Checkpoint Group | Exact Path Pattern (Excluded from Runtime) | Files | Size (Uncompressed) | Active Runtime Reference | Status |
|---|---|---:|---:|:---:|---|
| 1. Dense E5 | `VAIDH_APP_DATA/models/dense_e5/` (`model.safetensors`, `config.json`, tokenizer files) | `4` | `556 MB` (`float16` in `(1).zip`) / `1.11 GB` (`float32` in `_Updated.zip`) | No (precomputed rankings used) | **Excluded from runtime** |
| 2. Selected Reranker | `VAIDH_APP_DATA/models/selected_reranker/` (`model.safetensors`, `config.json`, tokenizer files) | `4` | `471 MB` | No (precomputed `A_all_negatives` outputs used) | **Excluded from runtime** |
| 3. 12-Role Meeting Classifier | `VAIDH_APP_DATA/models/meeting_classifier/` (`model.safetensors`, `config.json`, tokenizer files) | `4` | `133 MB` | No (`45` exported spans used) | **Excluded from runtime** |

- **Where copies currently reside:** `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0 (1).zip` (`1.01 GiB`, **gitignored**, NOT deployed) and `VAIDH_Applied_AI_Final_Submission_Updated.zip` (`1.66 GiB`, **untracked**, NOT deployed).
- **Why retained locally:** Per Phase 5 rules 19–20, they are the only local archival copies (with different CRC/precision between Dec 27 and Dec 28) and must not be deleted until confirmed backed up externally and after Render passes v1.1.0 production checks.

## 3. Still Pending Cleanup Decision (Optional)

- `README.md` still mentions `VAIDH_DATA_ONLY_FOR_RENDER.zip` on lines `146`, `160`, `188` — update to `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip` and `python3 -m zipfile -e VAIDH_DEPLOY_BUNDLE_v1.1.0.zip .`.
- `VAIDH_ANTIGRAVITY_DESIGN_KIT/` & `.zip` (`~800 KB`) and 7 older git-tracked `.md` reports (`~80 KB`) remain in repo root and can be removed if desired.
