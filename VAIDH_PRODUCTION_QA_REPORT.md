# VAIDH — Production QA Report (Master Handoff 02)

**Frontend tested:** `https://nav-vaidh-1.onrender.com`  
**Backend tested:** `https://nav-vaidh.onrender.com`  
**Local API script:** `verify_prod_v110.py` (`40` assertions + HTTP/2 CORS header probe via `curl -D -`)

**Verification run (`verify_prod_v110.py`):** **`40/40 PASS, 0 FAIL`** against live `https://nav-vaidh.onrender.com` + `https://nav-vaidh-1.onrender.com` on **`v1.1.0`**!

- `GET /api/status`: `mode=live_handoff_bundle`, `connected=9/12`, `load_ms=3391.6`, stale Task 12 warning **gone**.
- `GET /api/research?q=Q01&graph=true`: `graph_status=verified_query_seeded_path`, `['doc:sc-2438a5933b0f5db1', 'law:indian_contract_act_1872:section:74', 'doc:statute-contract-extract']` (`2` edges).
- `GET /api/meetings?matter=client_a`: `45` spans, `9` actions (no duplicate/stale count).
- `GET /api/evaluation?matter=client_a`: `artifact_manifest_summary: {"present": true, "file_count": 99, "bundle_version": "1.1.0"}` + `graph_path_audit: verified_query_seeded_path`.
- CORS allowlist (`nav-vaidh-1.onrender.com` allowed, `evil.example.com` blocked): **PASS**.
- Bidirectional isolation (`6` x `403` + `4` x `restricted_scope`) & security (`/.env`, traversal, invalid matter): **PASS**.
- `GET /api/explain` (live Groq API): **NOT TESTED**.
- Live Chrome screenshots: **BLOCKED** (Chrome remote debugging disabled).

## 1. Original Pre-Redeploy Snapshot (Historical Baseline — Superseded)

| Area | Check | Outcome | Observed Evidence |
|---|---|---|---|
| Frontend Delivery | `GET /` & `GET /app.js` | **PASS** | HTTP `200`, `37,321` B HTML, `83,118` B JS (`nav-vaidh.onrender.com` + `page-jump-input` present) |
| CORS Policy | `Origin: https://nav-vaidh-1.onrender.com` | **PASS** | HTTP/2 `200`, `access-control-allow-origin: https://nav-vaidh-1.onrender.com`, `vary: Origin` *(script's dict lookup was case-sensitive; verified via `curl -D -`)* |
| CORS Policy | `Origin: https://evil.example.com` | **PASS** | HTTP/2 `200`, no `access-control-allow-origin` header |
| System Status | `GET /api/status` (v1.1.0 contract) | **FAIL** | Still reports old `"Original Task 12 freeze report / artifact manifest was not present"` warning |
| Overview | `GET /api/overview?matter=client_a/b/public` | **PASS** | HTTP `200`, `pub_docs=248`, `pub_sources=9422` |
| Documents | `GET /api/documents` (`public`/`client_a`/`client_b`) | **PASS** | `248` authorized, `3` A private, `2` B private (`has_a=False`) |
| Hindi OCR Review | `GET /api/documents/statute-contract-source-hi` | **PASS** | `native=3182`, `ocr=2782`, `manual_review=True`, `replaced=False` |
| PDF Streaming | Public, Client A, Client B PDFs | **PASS** | HTTP `200`, `%PDF`, `application/pdf` (`1,844,543` / `278,601` / `278,348` B) |
| Research (`Q01`) | `GET /api/research?matter=public&q=Q01&graph=true` | **FAIL** | `graph_status=verified`, `path=None`, `edges=0` *(old backend container)* |
| Research (BM25) | Live free-text sparse query | **PASS** | HTTP `200`, `10` supporting hits |
| Research (`Q10`) | `client_a` vs `public` | **PASS** | `client_a`: connected (`3` hits), `public`: `restricted_scope` |
| Evidence & Claims | `GET /api/evidence?matter=client_a` | **PASS** | `9` claims, `pet_date=None`, `acc=0.6667`, `C07=Needs Review` |
| Version Lineage | `matter-a-response` `v1` & `v2` | **PASS** | Both HTTP `200` |
| Meetings | `GET /api/meetings?matter=client_a` | **FAIL** | `spans=45`, `actions=12` (expected `9` from v1.1.0) |
| Evaluation | `GET /api/evaluation?matter=client_a` | **FAIL** | `manifest_ver=None`, `graph_path_audit=None` *(old backend container)* |
| Sources & Audit | `/api/sources`, `/api/resolve-source`, `/api/export/audit` | **PASS** | `total=9422`, Hindi SRC connected, `51,104` B scoped audit export |
| Decision Router | `GET /api/decision/evaluate` | **PASS** | HTTP `200`, `mode=local_only`, `jev_status=missing_endpoint` |
| Cross-Matter Isolation | `6` x `403` Doc/PDF + `4` x `restricted_scope` | **PASS** | `10/10 PASS` (`MATTER_ACCESS_DENIED` / `restricted_scope`) |
| Security Boundaries | Path traversal, `/.env`, invalid matter | **PASS** | HTTP `404` / `404` / `400` |
| Groq LLM Live Call | `GET /api/explain` | **NOT TESTED** | External API skipped during automated QA |
| Browser Visual QA & Screenshots | Open `https://nav-vaidh-1.onrender.com/` in Chrome | **BLOCKED** | Chrome remote debugging disabled (`DevToolsActivePort` `ENOENT`) |

## 2. Counts

- **PASS:** `37` (`36` from script + CORS allowed verified case-insensitively via `curl -D -`)
- **FAIL:** `4` — **all 4 are the same single root cause:** Render Web Service (`https://nav-vaidh.onrender.com`) is still serving the pre-`995029d` backend container & old `VAIDH_DATA_ONLY_FOR_RENDER.zip`.
- **NOT TESTED:** `1` (`GET /api/explain` live Groq call)
- **BLOCKED:** `1` (live Chrome screenshots — enable `chrome://inspect/#remote-debugging`)

## 3. Next Steps to Achieve 100% Production Pass + Screenshots

1. In Render dashboard for Web Service **`nav-vaidh`**:
   - **Build Command:** `rm -rf backend_data && python3 -m zipfile -e VAIDH_DEPLOY_BUNDLE_v1.1.0.zip .`
   - **Start Command:** `python3 server.py --port $PORT`
   - Trigger **Manual Deploy → Deploy latest commit (`995029d`)**.
2. In Google Chrome, open `chrome://inspect/#remote-debugging` and enable remote debugging.
3. Reply **"done"** so I can re-run the live production verification script and capture screenshots of every workspace section.
