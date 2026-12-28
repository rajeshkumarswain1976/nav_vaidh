# VAIDH — Deployment Package Validation Report (v1.1.0)

**Package:** `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip`  
**Extraction root:** `backend_data/VAIDH_APP_DATA/` (`VAIDH_ARTIFACT_ROOT=backend_data/VAIDH_APP_DATA`)  
**Release gate status:** `READY_WITH_DOCUMENTED_LIMITATIONS`

## 1. Authoritative Archive Checksums & Integrity

| File | Size (Bytes) | SHA-256 | Result |
|---|---:|---|---|
| `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip` | `13,288,367` | `77ec5822ee24cc340e16ef9edc07fb47f44459b7405aae9e2a1f60c416529584` | **PASS** |
| `PACKAGE_VALIDATION_v1.1.0.json` | `1,680` | `afb1e300061cda3e9ca58eda7192e534a2fe1a2be2bbd187b1b8b7c479aaa25f` | **PASS** |
| `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0 (1).zip` *(archival ref only)* | `1,087,386,187` | `7a0db4354a39975464dcdfc9c0b2d0dbf6d28a6073655b28640e6af2eef99e9c` | **PASS** (retained, not runtime) |
| `VAIDH_DATA_ONLY_FOR_RENDER.zip` *(superseded, git-tracked)* | `15,623,152` | `4221415d0a3559cd02cbe4f88f7ce93067626115c7eab27ea54ff8aeaf88614d` | Superseded |

## 2. Check Summary

| Validation Check | Result | Measured Output |
|---|---|---|
| ZIP CRC integrity (`zipfile.testzip()`) | **PASS** | `None` (no corrupt member), `87` members |
| Archive path traversal safety | **PASS** | `0` absolute paths, `0` `..` segments |
| Extracted directory totals (`backend_data/`) | **PASS** | `87` files, `63,143,130` bytes (`60.22 MiB`) |
| On-disk SHA-256 vs `backend_data/PACKAGE_MANIFEST_SHA256.json` | **PASS** | `86/86 OK`, `missing=0`, `mismatched=0` |
| `PACKAGE_VALIDATION_v1.1.0.json` audited backend paths | **PASS** | `59/59` present & non-empty (`audited_paths_missing=[]`, `audited_paths_empty=[]`) |
| `APP_CONTRACT.json` valid & parsed | **PASS** | `10` top-level keys (`bundle_version: "1.0.0"`, `release_status: "READY_WITH_DOCUMENTED_LIMITATIONS"`) |
| Source PDFs present | **PASS** | `9/9` PDFs verified under `backend_data/VAIDH_APP_DATA/` |
| Unrestricted combined registry excluded | **PASS** | `0` matches for `*unified*registry*` (`unrestricted_combined_registry_included: false`) |
| Neural model checkpoints excluded | **PASS** | `0` `.safetensors`/`.bin`/`.pt`/`.pth`/`.pkl`/`.npy` files under `backend_data/` (`12` checkpoint files / `1,195,061,652` B excluded intentionally) |
| Petition payment date safeguard | **PASS** | `petition_payment_date: null`, `petition_payment_date_status: "explicitly_missing"` |
| Hindi Contract Act page 2 safeguard | **PASS** | `canonical_record_replaced: false`, `manual_visual_review_required: true` |

## 3. Source PDFs Verified (`9/9`)

1. `backend_data/VAIDH_APP_DATA/matters/matter-a/source_pdfs/petition.pdf`
2. `backend_data/VAIDH_APP_DATA/matters/matter-a/source_pdfs/response_v1.pdf`
3. `backend_data/VAIDH_APP_DATA/matters/matter-a/source_pdfs/response_v2.pdf`
4. `backend_data/VAIDH_APP_DATA/matters/matter-b/source_pdfs/private_note.pdf`
5. `backend_data/VAIDH_APP_DATA/matters/matter-b/source_pdfs/response.pdf`
6. `backend_data/VAIDH_APP_DATA/shared_public/source_pdfs/controlled_ocr_en_scan.pdf`
7. `backend_data/VAIDH_APP_DATA/shared_public/source_pdfs/controlled_ocr_hi_scan.pdf`
8. `backend_data/VAIDH_APP_DATA/shared_public/source_pdfs/statute-contract_source_en.pdf`
9. `backend_data/VAIDH_APP_DATA/shared_public/source_pdfs/statute_contract_source_hi.pdf`

## 4. Restored Hindi Contract Act Page 2 Text Verification

Both files absent from `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0 (1).zip` are present in `v1.1.0` and verified independently against the older Dec 27 archive and review metadata:

| File | Length | SHA-256 | Cross-Verification | Result |
|---|---:|---|---|---|
| `shared_public/data/hindi_contract_act_page2_native.txt` | `3,182` chars | `98169d95e13a689b905d4b5c59714f0407bc8fd1da318604a36fb725045aa574` | Matches Dec 27 archive AND `hindi_page2_review.native_text_sha256` | **PASS** |
| `shared_public/data/hindi_contract_act_page2_ocr_candidate.txt` | `2,782` chars | `1a713845be222841001c8400a447c484a1f5959a5042fbc6daefb4276afc9494` | Matches Dec 27 archive (`ocr_confidence: 0.9629502147436142`) | **PASS** |

## 5. Package Comparison vs Old Render Bundle (`VAIDH_DATA_ONLY_FOR_RENDER.zip`)

- **Present in `v1.1.0` only (added/restored):** `artifact_manifest.json`, `backend_data/DEPLOYMENT_PACKAGE_README.txt`, `backend_data/PACKAGE_MANIFEST_SHA256.json`, `backend_data/PACKAGE_VALIDATION.json`, `reports/handwritten_q1_q10_evidence.json`
- **Present in old Render ZIP only (intentionally excluded or superseded):** `PACKAGE_CONTENTS.json`, `PACKAGE_VALIDATION.json` (old), `shared_public/indexes/dense_index_config.json`, `shared_public/indexes/dense_passage_ids.json`, `shared_public/indexes/passages.jsonl`

## 6. Version Metadata Note

- Deployment bundle manifest (`PACKAGE_VALIDATION_v1.1.0.json`) is `v1.1.0` (`2026-12-28T15:41:08Z`).
- Inner `VAIDH_APP_DATA/APP_CONTRACT.json` and `artifact_manifest.json` retain `bundle_version: "1.0.0"` (`file_count_before_manifest: 99`, reflecting the full source export before excluding 12 model weights + unused binary indexes).
- No re-extraction was performed during this audit because the on-disk directory already matched `86/86` SHA-256 checksums.
