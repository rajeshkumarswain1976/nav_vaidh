# VAIDH — Production Data Verification Report

**Target v1.1.0 package:** `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip` (`13,288,367` B, SHA-256 `77ec5822ee24cc340e16ef9edc07fb47f44459b7405aae9e2a1f60c416529584`)  
**Comparison:** Local integrated `backend_data/VAIDH_APP_DATA/` vs Live Render `https://nav-vaidh.onrender.com`

| Data Check | Expected (v1.1.0) | Local `backend_data/` | Live Render Backend | Result |
|---|---|---|---|---|
| `VAIDH_ARTIFACT_ROOT` | `backend_data/VAIDH_APP_DATA` | `VAIDH_APP_DATA` (`live_handoff_bundle`) | `VAIDH_APP_DATA` (`live_handoff_bundle`) | **PASS** |
| Connected artifacts | `9 / 12` (3 model weights excluded) | `9 / 12` | `9 / 12` | **PASS** |
| Startup load time | Fast stdlib load | `325.59 ms` | `3,525.5 ms` (cold free-tier CPU) | **PASS** |
| `artifact_manifest_summary` | Present (`bundle_version: "1.1.0"`) | Present (`1.1.0`) | **Missing (`keys_ams=[]`)** | **FAIL** (stale backend) |
| Stale Task 12 warning suppressed | Not emitted | Suppressed | **Still emitted** | **FAIL** (stale backend) |
| Public docs / sources | `248` authorized / `9,422` sources | `248` / `9,422` | `248` / `9,422` | **PASS** |
| Client A / B private PDFs | `2` / `2` (`3` / `2` private rows) | `3` / `2` | `3` / `2` | **PASS** |
| Hindi page 2 native & OCR text | `3,182` / `2,782` chars, `replaced=False`, `manual_review=True` | `3,182` / `2,782` | `3,182` / `2,782` | **PASS** |
| `Q01` verified 2-hop graph path | `verified_query_seeded_path`, `3` nodes, `2` edges | Present (`2` edges) | **`verified`, `path=None`, `edges=0`** | **FAIL** (stale backend) |
| `Q10` Client A vs Public | Connected (A) / `restricted_scope` (public) | `supporting=2` / restricted | `supporting=3` / restricted | **PASS** (scope) / note delta |
| `C01–C09` claim verification | `9` claims, `acc=0.6667`, `pet_date=None`, `C07` `source_record_not_found` | Verified | Verified | **PASS** |
| `matter-a-response` `v1` & `v2` | Both resolvable | `200` / `200` | `200` / `200` | **PASS** |
| Client A meeting transcript & actions | `45` spans / `9` actions | `45` / `9` | `45` / **`12`** | **FAIL** (stale backend) |
| `9` PDFs & `3` sampled streams | `%PDF`, `application/pdf` | `PASS` | `PASS` (`1.84 MB` / `278 KB` / `278 KB`) | **PASS** |
| Scoped audit export (`client_a`) | JSON scoped to `client_a` | `51,104` B | `51,104` B | **PASS** |
| Client A ↔ B isolation (`6` x `403` + `4` x `restricted_scope`) | Zero cross-matter leaks | `10/10 PASS` | `10/10 PASS` | **PASS** |
| CORS allowlist (`nav-vaidh-1.onrender.com` vs `evil.example.com`) | Allow prod frontend, block untrusted | N/A (same-origin) | Verified via `curl -D -` HTTP/2 lowercase headers | **PASS** |

**Summary:** Data integrity, PDFs, Hindi text, claims, payment date `null`, and Client A↔B isolation are **PASS** in production; **4 checks FAIL solely because the Render Web Service has not yet redeployed `995029d` + `VAIDH_DEPLOY_BUNDLE_v1.1.0.zip`**.
