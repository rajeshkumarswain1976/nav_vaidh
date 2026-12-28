# VAIDH — Security & Matter Isolation Report

**Scope:** Bidirectional `client_a` ↔ `client_b` ↔ `public` isolation, path traversal, static exposure, secret hygiene, and CSP/security headers.

## 1. Access Control & Isolation Verification

| Test Case | Expected | Actual | Result |
|---|---|---|---|
| `GET /api/documents/matter-a-petition?matter=client_b` | HTTP `403` | HTTP `403` (`MATTER_ACCESS_DENIED`) | **PASS** |
| `GET /api/documents/matter-b-private_note?matter=client_a` | HTTP `403` | HTTP `403` (`MATTER_ACCESS_DENIED`) | **PASS** |
| `GET /api/documents/matter-a-petition?matter=public` | HTTP `403` | HTTP `403` (`MATTER_ACCESS_DENIED`) | **PASS** |
| `GET /api/pdf/matter-a-petition?matter=client_b` | HTTP `403` | HTTP `403` (`MATTER_ACCESS_DENIED`) | **PASS** |
| `GET /api/pdf/matter-b-private_note?matter=client_a` | HTTP `403` | HTTP `403` (`MATTER_ACCESS_DENIED`) | **PASS** |
| `GET /api/pdf/matter-b-private_note?matter=public` | HTTP `403` | HTTP `403` (`MATTER_ACCESS_DENIED`) | **PASS** |
| `GET /api/evidence?matter=client_b` | No Client A claims | HTTP `200`, `restricted_scope` | **PASS** |
| `GET /api/evidence?matter=public` | No Client A claims | HTTP `200`, `restricted_scope` | **PASS** |
| `GET /api/meetings?matter=client_b` | No Client A spans | HTTP `200`, `restricted_scope` | **PASS** |
| `GET /api/meetings?matter=public` | No Client A spans | HTTP `200`, `restricted_scope` | **PASS** |
| `GET /api/research?matter=public&q=Q10` | No Client A result | HTTP `200`, `restricted_scope` | **PASS** |
| `GET /api/documents?matter=client_b` list leak check | Zero `client_a` docs | `has_a=False` (`2` private B docs only) | **PASS** |
| Unit tests: `test_a_to_b_and_b_to_a_isolation`, `test_cache_key_isolation_and_public_eval_guard`, `test_meeting_isolation_and_absent_owner_deadline`, `test_scoped_export_isolation` | Pass | All `ok` (`13/13` suite) | **PASS** |
| Exported `client_isolation_report` (`INV-2026-017`) | No overlap | `client_a_test_marker_present_in_b_private_text: false`, `client_a_source_id_overlap_with_b: false`, `client_a_meeting_accessible_to_b: false`, `matter_specific_cache_keys_distinct: true` | **PASS** |
| Unrestricted combined registry absent from `v1.1.0` | `0` files | `[]` (no `*unified*registry*` in `backend_data/`) | **PASS** |

## 2. Web / Filesystem / Secret Controls

| Control | Test | Actual | Result |
|---|---|---|---|
| Path traversal on `/assets/vaidh/` | `GET /assets/vaidh/../../server.py` (unit test) | HTTP `403` | **PASS** |
| Encoded traversal on `/api/pdf/` | `GET /api/pdf/..%2F..%2F.env?matter=public` | HTTP `404` | **PASS** |
| Direct `.env` access | `GET /.env` | HTTP `404` | **PASS** |
| Direct `backend_data` access | `GET /backend_data/VAIDH_APP_DATA/APP_CONTRACT.json` | HTTP `404` | **PASS** |
| Invalid matter parameter | `GET /api/overview?matter=client_c` | HTTP `400` | **PASS** |
| Security response headers (`GET /`) | CSP + `X-Frame-Options: DENY` + `nosniff` | Present (`style-src 'self'`, `script-src 'self'`, `frame-ancestors 'none'`) | **PASS** |
| `.env` handling in this audit | Never read/printed/exposed | `.env` untouched and unread | **PASS** |
| `JevClient` placeholder safeguard | Reject `PASTE_YOUR_*` & non-HTTP(S) URLs | Fixed in `decision/jev_client.py` (`awaiting_api_key`) | **PASS** |

## 3. Documented Security & Scope Limitations

1. **In-memory audit log:** `_audit_events` is capped at `250` events in memory and resets on server restart (no persistent tamper-evident database).
2. **No user authentication / RBAC layer:** Matter scoping relies on the requested `matter` parameter (designed as a single-user local/demo workbench, not a multi-tenant internet-facing auth system).
3. **`C07` claim check honesty:** `C07` is designed to test cross-matter isolation, and its recorded outcome in `claim_predictions.jsonl` is `Needs Review` (`source_record_not_found`) — preserved verbatim rather than overstated as a confirmed access block.
4. **Placeholder external credentials:** `JEV_ENABLED` / `GROQ_ENABLED` transmit metadata/summaries only when explicitly configured with valid keys and endpoints; full private Client A/B document text is never sent to Jev by default.
5. **External deployment hardening (if exposed publicly):** Add authentication, persistent audit storage, rate limiting, and explicit `CORS_ALLOWED_ORIGINS` (currently allows `https://*.onrender.com` and localhost by default).
