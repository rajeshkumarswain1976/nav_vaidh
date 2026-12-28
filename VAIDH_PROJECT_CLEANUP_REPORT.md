# VAIDH — Project Cleanup Report

**Workspace:** `/Users/rajeshkumarswain/Desktop/vaidh`  
**Authoritative runtime package:** `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip` (`13,288,367` B)  
**Validation reference:** `PACKAGE_VALIDATION_v1.1.0.json` (`1,680` B)  
**Status:** **PASS** (safe conservative cleanup completed; `3,046,781,901` B / `2.84 GiB` recovered)

## 1. Pre-Cleanup Dependency & Reference Audit

Executed reference search across active source and config files:

```bash
grep -rn "VAIDH_BACKEND_COMPLETE_HANDOFF\|VAIDH_DATA_ONLY_FOR_RENDER\|VAIDH_BACKEND_LITE\|VAIDH_Applied_AI_Final_Submission" \
  server.py backend/ decision/ web/ tests/ requirements.txt .gitignore
```

- **Result:** Only `.gitignore:5` (`VAIDH_BACKEND_COMPLETE_HANDOFF*.zip`) matched. Zero runtime code imports or references any superseded archive.
- **Git-tracked ZIPs (`git ls-files -- "*.zip"`):**
  - `VAIDH_ANTIGRAVITY_DESIGN_KIT.zip` (retained)
  - `VAIDH_DATA_ONLY_FOR_RENDER.zip` (retained; flagged for explicit `git rm` by user)

## 2. Cleanup Inventory & Actions (Rounds 1 & 2)

| Path | Size | Category | Active Code Ref | Submission / SoT Ref | Action | Rationale |
|---|---:|---|---|---|---|---|
| `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0.zip` | `1,267,831,712` B (`1.18 GiB`) | Superseded Dec 27 handoff ZIP (untracked, gitignored) | No | Superseded by `(1).zip` + `v1.1.0` | **DELETED (Round 1)** | Only 2 files unique vs `(1).zip` + `v1.1.0` were the 2 Hindi `.txt` files; verified byte-identical SHA-256 against `backend_data/VAIDH_APP_DATA/shared_public/data/` prior to deletion. |
| `VAIDH_Applied_AI_Final_Submission.zip` | `1,778,950,189` B (`1.66 GiB`) | Superseded submission ZIP (untracked) | No | Superseded by `_Updated.zip` | **DELETED (Round 1)** | Verified identical `163` namelist entries vs `VAIDH_Applied_AI_Final_Submission_Updated.zip` (`1,778,953,571` B); only 6 files updated in `_Updated.zip`. |
| `VAIDH_Applied_AI_Final_Submission/` | `1,827,756` KiB (`1.74 GiB`) | Stale unpacked submission dir (untracked) | No | Superseded by `_Updated.zip` | **DELETED (Round 2)** | Identical `163` paths vs `_Updated.zip`, with the same 6 stale pre-update files (`PACKAGE_MANIFEST_SHA256.json`, `groq_client.py`, `jev_client.py`, `web/app.js`, `web/index.html`, `web/styles.css`). |
| `VAIDH_API_CONNECTION_MATRIX.md`, `VAIDH_DEVELOPMENT_QA_REPORT.md`, `VAIDH_IMPLEMENTATION_GAP_REPORT.md`, `VAIDH_INTEGRATION_STATUS.md` | `14,162` B (`~14 KiB`) | Superseded draft reports (untracked) | No | Replaced by the 6 final Master Handoff 01 reports | **DELETED (Round 2)** | Earlier turn drafts replaced by verified v1.1.0 final reports. |
| `__pycache__/`, `.DS_Store` | `~30 KiB` | Regenerable cache & OS metadata | No | No | **DELETED (Round 2)** | Safe temporary cleanup. |
| `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0 (1).zip` | `1,087,386,187` B (`1.01 GiB`) | Full research/model archive (untracked, gitignored) | No (runtime) | **Yes** — only local copy of Dec 28 `float16` `dense_e5` (`556 MB`), re-exported `selected_reranker`/`meeting_classifier` weights, and `task12_freeze_export_report.json` | **RETAINED (awaiting confirmation)** | Verified CRC mismatch vs Dec 27 `float32` weights inside `VAIDH_Applied_AI_Final_Submission_Updated.zip`; not auto-deleted to avoid losing the only Dec 28 model backup. |
| `VAIDH_DATA_ONLY_FOR_RENDER.zip` | `15,623,152` B (`14.9 MiB`) | Old Dec 27 Render bundle (**git-tracked**) | Referenced in `README.md` lines 146, 160, 188 | Superseded by `v1.1.0` | **RETAINED (flagged)** | Git-tracked and referenced in `README.md`; remove via `git rm` together with updating `README.md` to `v1.1.0` upon user confirmation. |
| `VAIDH_Applied_AI_Final_Submission_Updated.zip` | `1,778,953,571` B (`1.66 GiB`) | Updated submission package (untracked) | No | Yes (official deliverable) | **RETAINED** | Latest full submission archive. |
| `VAIDH_Applied_AI_Final_Submission_Compact.zip` | `24,905,175` B (`23.8 MiB`) | Compact submission package (untracked) | No | Yes (official deliverable) | **RETAINED** | Compact submission archive. |
| `MISSING_ARTEFACTS.md`, `PACKAGE_AUDIT_REPORT.md`, `REPRODUCIBILITY_TEST_REPORT.md`, `VAIDH_BACKEND_ARTEFACT_INVENTORY.md`, `VAIDH_BACKEND_INTEGRATION_REPORT.md`, `VAIDH_COMPLETE_AUDIT_REPORT.md`, `VAIDH_FINAL_QA_REPORT.md` | `~80 KiB` | Earlier **git-tracked** historical reports | No | Git history / audit provenance | **RETAINED (flagged)** | Tracked in git; remove with `git rm` if you want a leaner repo root. |
| `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip`, `PACKAGE_VALIDATION_v1.1.0.json`, `backend_data/` | `~73 MiB` | Authoritative v1.1.0 runtime inputs & data | **Yes** (`VAIDH_ARTIFACT_ROOT`) | Yes | **RETAINED** | Current verified runtime package (`86/86` SHA-256). |
| `VAIDH_ANTIGRAVITY_DESIGN_KIT/` & `.zip` | `~800 KiB` | Design kit (`.zip` git-tracked) | Asset origin | Yes | **RETAINED** | Preserved intact. |
| `notebookvaidh.ipynb`, `notebookvaidhcheck (3).ipynb` | `2.5M` / `1.8M` | Authoritative / reference notebooks | Reference | Yes | **RETAINED** | Preserved intact. |
| `server.py`, `backend/`, `decision/`, `web/`, `tests/`, `assets/`, `docs/`, `reports/`, `requirements.txt`, `.env.example`, `README.md`, `LICENSE` | — | Active codebase & docs | **Yes** | Yes | **RETAINED** | Preserved intact. |
| `.env` | `589` B | Local secrets | **Yes** (optional keys) | Local only | **RETAINED (unread)** | Never read, modified, or exposed. |
| `~/Downloads/VAIDH_BACKEND_LITE_UNDER_100MB.zip` | Outside workspace | External superseded archive | No | Outside scope | **NOT TOUCHED** | Outside `/Users/rajeshkumarswain/Desktop/vaidh`. |

## 3. Total Space Recovered

- **Round 1 deleted:** `2` superseded ZIPs (`3,046,781,901` B / `2.84 GiB`)
- **Round 2 deleted:** `VAIDH_Applied_AI_Final_Submission/` (`~1.74 GiB`) + `4` superseded untracked `.md` drafts (`14,162` B) + `__pycache__/` + `.DS_Store`
- **Combined recovery:** **`~4.58 GiB`**
- **Pre-deletion Hindi hash proof:**
  - `hindi_contract_act_page2_native.txt`: `OLD==V11: True` (`98169d95e13a689b905d4b5c59714f0407bc8fd1da318604a36fb725045aa574`)
  - `hindi_contract_act_page2_ocr_candidate.txt`: `OLD==V11: True` (`1a713845be222841001c8400a447c484a1f5959a5042fbc6daefb4276afc9494`)

## 4. Optional Remaining Removals (Confirm Before Deleting)

1. `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0 (1).zip` (`1.0 GiB`) — only local backup of Dec 28 `float16` model checkpoints + `task12_freeze_export_report.json`.
2. `git rm VAIDH_DATA_ONLY_FOR_RENDER.zip` (`15 MB`) — git-tracked and referenced in `README.md` lines 146, 160, 188.
3. Earlier git-tracked `.md` reports (`MISSING_ARTEFACTS.md`, `PACKAGE_AUDIT_REPORT.md`, `REPRODUCIBILITY_TEST_REPORT.md`, `VAIDH_BACKEND_ARTEFACT_INVENTORY.md`, `VAIDH_BACKEND_INTEGRATION_REPORT.md`, `VAIDH_COMPLETE_AUDIT_REPORT.md`, `VAIDH_FINAL_QA_REPORT.md`).
