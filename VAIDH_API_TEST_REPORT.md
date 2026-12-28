# VAIDH — Live HTTP API Test Report

**Server command:** `VAIDH_ARTIFACT_ROOT=backend_data/VAIDH_APP_DATA VAIDH_HOST=127.0.0.1 python3 server.py --port 18123`  
**Script:** `verify_http_v110.py` (server terminated cleanly on completion)  
**Summary:** **44 / 44 PASS, 0 FAIL**

| # | Check / Endpoint | Result | Key Observed Output |
|---:|---|---|---|
| 1 | Server startup & `GET /api/status` | **PASS** | `port=18123` |
| 2 | `GET /` (HTML shell + CSP / `X-Frame-Options`) | **PASS** | HTTP `200`, `37,321` B, `csp=True` |
| 3 | `GET /app.js` | **PASS** | HTTP `200`, `83,118` B |
| 4 | `GET /styles.css` | **PASS** | HTTP `200`, `30,415` B |
| 5 | `GET /assets/vaidh/01_welcome_courthouse.jpg` | **PASS** | HTTP `200`, `45,983` B, `image/jpeg` |
| 6 | `GET /api/status` | **PASS** | HTTP `200`, `mode=live_handoff_bundle`, `connected=9/12`, `load_ms=325.59`, `hindi_accepted=False`, `neural_ready=False`, `jev_mode=awaiting_api_key` |
| 7 | `GET /api/overview?matter=client_a` | **PASS** | HTTP `200`, `pub_docs=248` |
| 8 | `GET /api/overview?matter=client_b` | **PASS** | HTTP `200`, `pub_docs=248` |
| 9 | `GET /api/overview?matter=public` | **PASS** | HTTP `200`, `pub_docs=248` |
| 10 | `GET /api/documents?matter=public` | **PASS** | HTTP `200`, `returned=80` (UI cap), `total_authorized=248` |
| 11 | `GET /api/documents?matter=client_a` | **PASS** | HTTP `200`, `private=3`, `private_pdfs=['matter-a-petition', 'matter-a-response']` |
| 12 | `GET /api/documents?matter=client_b` | **PASS** | HTTP `200`, `private=2`, `has_a=False`, `private_pdfs=['matter-b-private_note', 'matter-b-response']` |
| 13 | `GET /api/documents/statute-contract-source-hi?matter=public&version=v1` | **PASS** | HTTP `200`, `native=3182`, `ocr=2782`, `manual_review=True`, `replaced=False`, `conf=0.963` |
| 14 | `GET /api/pdf/statute-contract-source-hi?matter=public` | **PASS** | HTTP `200`, `1,844,543` B, `application/pdf` |
| 15 | `GET /api/pdf/matter-a-petition?matter=client_a` | **PASS** | HTTP `200`, `278,601` B, `application/pdf` |
| 16 | `GET /api/pdf/matter-b-private_note?matter=client_b` | **PASS** | HTTP `200`, `278,348` B, `application/pdf` |
| 17 | `GET /api/research?matter=public&q=Q01&method=hybrid_rrf_rerank&graph=true` | **PASS** | HTTP `200`, `supporting=10`, `graph_status=verified_query_seeded_path`, `2` edges |
| 18 | `GET /api/research?matter=public&q=liquidated+damages+...&method=sparse&graph=false` | **PASS** | HTTP `200`, `supporting=10`, live BM25 |
| 19 | `GET /api/research?matter=client_a&q=Q10&method=hybrid_rrf_rerank&graph=true` | **PASS** | HTTP `200`, `supporting=2`, `graph_status=no_verified_path` |
| 20 | `GET /api/research?matter=public&q=Q10&method=hybrid_rrf_rerank&graph=true` | **PASS** | HTTP `200`, `status=restricted_scope` |
| 21 | `GET /api/evidence?matter=client_a` | **PASS** | HTTP `200`, `9` claims, `petition_payment_date=None`, `C07–C09=Needs Review`, `acc=0.6667` |
| 22 | `C07` abstention rationale check | **PASS** | `source_record_not_found`, `source_found_and_resolved=False` |
| 23 | Version lineage `matter-a-response` `v1` & `v2` | **PASS** | Both HTTP `200` (`v1`, `v2` resolved) |
| 24 | `GET /api/meetings?matter=client_a` | **PASS** | HTTP `200`, `45` spans, `9` actions, `12` roles |
| 25 | `GET /api/evaluation?matter=client_a` | **PASS** | HTTP `200`, `manifest_ver=1.1.0`, `graph_path_audit` present |
| 26 | `GET /api/sources?matter=public&offset=0&limit=25` | **PASS** | HTTP `200`, `total=9422`, `returned=25` |
| 27 | `GET /api/resolve-source?matter=public&source_id=SRC_0a3e4a18fc4679a06ecf` | **PASS** | HTTP `200`, `status=connected` |
| 28 | `GET /api/export/audit?matter=client_a` | **PASS** | HTTP `200`, `51,104` B, `application/json` |
| 29 | `GET /api/decision/evaluate?matter=public&document_id=statute-contract-source-hi` | **PASS** | HTTP `200`, local fallback active after `jev_client.py` fix |
| 30 | Isolation: Doc A via B | **PASS** | HTTP `403`, `MATTER_ACCESS_DENIED` |
| 31 | Isolation: Doc B via A | **PASS** | HTTP `403`, `MATTER_ACCESS_DENIED` |
| 32 | Isolation: Doc A via public | **PASS** | HTTP `403`, `MATTER_ACCESS_DENIED` |
| 33 | Isolation: PDF A via B | **PASS** | HTTP `403`, `MATTER_ACCESS_DENIED` |
| 34 | Isolation: PDF B via A | **PASS** | HTTP `403`, `MATTER_ACCESS_DENIED` |
| 35 | Isolation: PDF B via public | **PASS** | HTTP `403`, `MATTER_ACCESS_DENIED` |
| 36 | Isolation: Evidence B | **PASS** | HTTP `200`, `status=restricted_scope` |
| 37 | Isolation: Evidence public | **PASS** | HTTP `200`, `status=restricted_scope` |
| 38 | Isolation: Meetings B | **PASS** | HTTP `200`, `status=restricted_scope` |
| 39 | Isolation: Meetings public | **PASS** | HTTP `200`, `status=restricted_scope` |
| 40 | Encoded path traversal `/api/pdf/..%2F..%2F.env` | **PASS** | HTTP `404` |
| 41 | Direct `/.env` | **PASS** | HTTP `404` |
| 42 | Direct `/backend_data/VAIDH_APP_DATA/APP_CONTRACT.json` | **PASS** | HTTP `404` |
| 43 | Invalid matter `/api/overview?matter=client_c` | **PASS** | HTTP `400` |
| 44 | Unimplemented `POST /api/upload` | **PASS** | HTTP `501` |

## Endpoints Not Exercised Against External Services

- `GET /api/explain` (optional live Groq LLM API): **NOT TESTED** in this audit to avoid external API charges/failures.
- Live Jev HTTP POST (optional external Jev endpoint): **NOT TESTED** because `.env` contains placeholder values (`jev_mode: awaiting_api_key`).

## Note on First Run vs Final Run

The initial probe used guessed route/key names (e.g. `POST /api/research/query`, `hindi_page_2_review`). Aligning the probe to `server.py`'s real GET routes (`hindi_page2_review`, `supporting_evidence`, `graph.verified_path`, `outcome`, `minutes.actions`, `report.artifact_manifest_summary`) plus fixing `decision/jev_client.py` brought the suite to **44/44 PASS, 0 FAIL**.
