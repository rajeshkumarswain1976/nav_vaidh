<div align="center">

<img src="assets/vaidh/vaidh_logo.svg" alt="VAIDH Scales of Justice Logo" width="84" />

# VAIDH

**Evidence-Assured, Jev-Assisted, Ensemble-Driven Legal Intelligence System**

*Understand the law. Examine the evidence. Make informed decisions.*

[![Live Web App](https://img.shields.io/badge/Live%20Web%20App-nav--vaidh--1.onrender.com-111C2D?style=for-the-badge&logo=render&logoColor=B59A68)](https://nav-vaidh-1.onrender.com)
[![Backend API](https://img.shields.io/badge/Backend%20API-nav--vaidh.onrender.com-527C73?style=for-the-badge&logo=python&logoColor=white)](https://nav-vaidh.onrender.com/api/status)
[![Python](https://img.shields.io/badge/Python-3.9%2B%20Stdlib%20Core-1B2A40?style=for-the-badge&logo=python&logoColor=B59A68)](requirements.txt)
[![Tests](https://img.shields.io/badge/Tests-13%20%2F%2013%20Passing-527C73?style=for-the-badge)](tests/test_vaidh.py)
[![Status](https://img.shields.io/badge/Status-PACKAGED__WITH__DOCUMENTED__LIMITATIONS-B59A68?style=for-the-badge)](MISSING_ARTEFACTS.md)

[Live App](https://nav-vaidh-1.onrender.com) · [API Health Check](https://nav-vaidh.onrender.com/api/status) · [2-Page Technical Report](reports/TECHNICAL_REPORT.pdf) · [Notebook (Cells 1–53)](notebookvaidh.ipynb) · [Missing Artefacts](MISSING_ARTEFACTS.md)

</div>

---

## Live Deployment Quick Links

| Section | Live Frontend URL | Backend API Endpoint |
| --- | --- | --- |
| **Welcome Page** | [nav-vaidh-1.onrender.com](https://nav-vaidh-1.onrender.com/) | [`/api/status`](https://nav-vaidh.onrender.com/api/status) |
| **01 · Workspace Overview** | [`#overview`](https://nav-vaidh-1.onrender.com/#overview) | [`/api/overview?matter=client_a`](https://nav-vaidh.onrender.com/api/overview?matter=client_a) |
| **02 · Document Intelligence & Jev Triage** | [`#documents`](https://nav-vaidh-1.onrender.com/#documents) | [`/api/documents?matter=client_a`](https://nav-vaidh.onrender.com/api/documents?matter=client_a) |
| **03 · Legal Research & Groq LLM** | [`#research`](https://nav-vaidh-1.onrender.com/#research) | [`/api/research?matter=public&q=Q04`](https://nav-vaidh.onrender.com/api/research?matter=public&q=Q04) |
| **04 · Evidence Review & Claims (`C01–C09`)** | [`#evidence`](https://nav-vaidh-1.onrender.com/#evidence) | [`/api/evidence?matter=client_a&version=v2`](https://nav-vaidh.onrender.com/api/evidence?matter=client_a&version=v2) |
| **05 · Meeting Intelligence & Minutes** | [`#meetings`](https://nav-vaidh-1.onrender.com/#meetings) | [`/api/meetings?matter=client_a`](https://nav-vaidh.onrender.com/api/meetings?matter=client_a) |
| **06 · Evaluation & Dependability** | [`#evaluation`](https://nav-vaidh-1.onrender.com/#evaluation) | [`/api/evaluation?matter=public`](https://nav-vaidh.onrender.com/api/evaluation?matter=public) |
| **07 · Sources & Audit Trail** | [`#sources`](https://nav-vaidh-1.onrender.com/#sources) | [`/api/sources?matter=client_a`](https://nav-vaidh.onrender.com/api/sources?matter=client_a) |

---

## Visual Walkthrough (Real Application Screenshots)

### Page 1 — Welcome & Core Capabilities
<p align="center">
  <img src="docs/screenshots/01_welcome_page.png" alt="VAIDH Welcome Page with courthouse hero, Scales of Justice crest, and 6 capabilities" width="100%" />
</p>

### Page 2 — Focused Workspace Views (7 Sections)

| 01 · Workspace Overview & Live Readiness | 02 · Document Intelligence & Jev Decision Triage |
| :---: | :---: |
| <img src="docs/screenshots/02_workspace_overview.png" alt="VAIDH Workspace Overview" width="100%" /> | <img src="docs/screenshots/03_documents_and_jev.png" alt="VAIDH Document Intelligence and Jev panel" width="100%" /> |
| **03 · Legal Research & Groq Grounded Explanation** | **04 · Evidence Review (`v1`/`v2`) & Claim Checks (`C01–C09`)** |
| <img src="docs/screenshots/04_legal_research_and_groq.png" alt="VAIDH Legal Research and Groq LLM panel" width="100%" /> | <img src="docs/screenshots/05_evidence_and_claims.png" alt="VAIDH Evidence Review and Claim Verification" width="100%" /> |
| **05 · Meeting Intelligence, 12 Roles & Revisions (`→ S020`)** | **06 · Evaluation: Cell 48 vs `C01–C09` Distinction** |
| <img src="docs/screenshots/06_meetings_and_minutes.png" alt="VAIDH Meeting Intelligence and Minutes" width="100%" /> | <img src="docs/screenshots/07_evaluation_and_cell48.png" alt="VAIDH Evaluation and Cell 48 separation" width="100%" /> |

### 2-Page Academic Technical Report Preview
<p align="center">
  <img src="docs/screenshots/08_technical_report.png" alt="VAIDH 2-page Technical Report PDF preview" width="88%" />
</p>

---

## System Architecture

```mermaid
flowchart LR
  A["PDFs & Legal Corpus<br/>(244 docs · 9,401 passages)"] --> B["Extraction, EN/HI OCR<br/>& Duplicate SHA-256"]
  B --> C["Source-Linked NER<br/>+ Optional Jev Triage"]
  B --> D["BM25 (Live) + Dense E5<br/>+ Hybrid RRF"]
  D --> E["Cross-Encoder Reranker<br/>(A_all_negatives)"]
  E --> F["Evidence-Backed Graph<br/>(24 nodes · 52 edges)"]
  F --> G["Unified Source Resolver<br/>(9,422 Public · +124 A · +15 B)"]
  C --> G
  G --> H["Evidence Review (v1/v2)<br/>& 9 Claim Checks"]
  G --> I["Meeting Intelligence<br/>(45 spans · 12 roles)"]
  G --> J["Optional Groq LLM<br/>(Citation-Locked Summary)"]
  H & I & J --> K["Two-Page Web UI<br/>(Welcome + 7 Focused Views)"]
```

### Design & Security Principles
- **Strict Backend Matter Isolation:** `client_a`, `client_b`, and `public` are enforced on the Python backend (`backend/access_control.py`). Cross-matter PDFs, documents, `Q10`, meeting transcripts, and citations return HTTP `403` and record `access_denied` audit events.
- **Zero Fabricated Legal Outputs:** Missing petition payment dates stay **`Not stated`** (never replaced by invoice due date `15 March 2026`); unaccepted Hindi Contract Act page 2 OCR stays **`Review required`**; uncertain claims (`C07–C09`) stay **`Needs Review`**.
- **Zero Mandatory External API Keys:** Core retrieval (BM25), knowledge-graph traversal, PDFs, payments, claims, minutes, and local triage work 100% offline. **Jev** and **Groq** activate automatically only when keys are configured.

---

## ML Models, Ablations & Verified Results

| Component | Model / Method | Exact Exported Metric | Notes |
| --- | --- | --- | --- |
| **Sparse Retrieval** | Okapi BM25 (`9,401` passages) | Recall@5 = **`1.0000`** (`n=10`) | Runs **live** in pure Python (`backend/retrieval_engine.py`) |
| **Dense Retrieval** | `intfloat/multilingual-e5-base` | Recall@5 = **`1.0000`** (`n=10`) | Frozen `1.11 GB` checkpoint; exported `Q01–Q09` hits live |
| **Hybrid Baseline** | BM25 + E5 + RRF | Recall@5 = **`1.0000`**, MRR@5 = **`0.7583`** | Fixed top-20 candidate pool |
| **Reranker A (Selected)** | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (`80` pairs) | Val MRR@5 = **`1.0`**, Public MRR@5 = **`0.8500`** | Frozen checkpoint `A_all_negatives` |
| **Reranker B (Ablation)** | Same base, excludes 30 hard negatives (`50` pairs) | Val MRR@5 = **`1.0`**, Public MRR@5 = **`0.9000`** | Validation tied (`n=3`); tie-break unrecorded; weights missing from handoff |
| **Meeting Classifier** | Fine-tuned `microsoft/MiniLM-L12-H384-uncased` (`12` roles) | Macro-F1: `0.0245` → **`0.8072`** (Acc **`77.74%`**) | `public_eval`, `n=337` spans; Client A excluded from training |
| **Claim Verification** | Deterministic rule-based checker (`C01–C09`) | Accuracy **`66.67%`** (`6/9`), **`0`** false acceptances | `3` Supported · `3` Unsupported · `3` Needs Review |
| **Cell 48 Pair Check** | Reviewed reranker training CSV audit | **`80`** pairs (`27` pos / `53` neg), `0` family overlap | **Separate** from `C01–C09` payment claim verification |

---

## Code & Implementation Highlights

**Pure-Python Okapi BM25 ([`backend/retrieval_engine.py`](backend/retrieval_engine.py))** — zero external dependencies, lazy-loaded over all 9,401 passages:
```python
for doc_idx, tf in postings:
    dlen = self.doc_lens[doc_idx]
    denom = tf + self.k1 * (1.0 - self.b + self.b * (dlen / self.avgdl))
    scores[doc_idx] = scores.get(doc_idx, 0.0) + term_idf * ((tf * (self.k1 + 1.0)) / denom)
```

**Backend Matter-Level Isolation ([`backend/access_control.py`](backend/access_control.py))** — fails closed on unknown or cross-matter scopes and excludes `public_eval`:
```python
if owner == "public_eval":
    return False
return owner in MATTER_ALLOWED_VISIBILITY[normalize_matter(active_matter)]
```

**Optional Groq Grounded Explanation ([`backend/groq_client.py`](backend/groq_client.py))** — citation-locked prompt, Cloudflare-safe `User-Agent`, automatic fallback to active Groq chat model on `404 model_not_found`:
```python
if first_exc.code == 404 and "model_not_found" in err_text:
    fallback_model = self._pick_available_chat_model(api_key, base_url)
```

---

## Repository Structure

```text
nav_vaidh/
├── server.py                        # HTTP server (API, PDF stream, CORS, static UI)
├── backend/
│   ├── config.py                    # Env & zero-restart .env loader
│   ├── access_control.py            # Matter RBAC & matter-scoped cache keys
│   ├── handoff_store.py             # VAIDH_APP_DATA v1.0.0 bundle loader
│   ├── retrieval_engine.py          # Live Okapi BM25 + BFS knowledge graph
│   ├── service.py                   # All 7 workspace section services & resolver
│   ├── groq_client.py               # Optional citation-locked Groq client
│   └── artifacts.py                 # Generic fallback validator
├── decision/                        # Optional Jev + deterministic local router
├── web/                             # Welcome + 7 focused Workspace views
├── assets/vaidh/                    # Scales of Justice SVG logo + 8 editorial JPGs
├── docs/screenshots/                # Real captured screenshots of running app
├── reports/TECHNICAL_REPORT.pdf     # Exact 2-page technical report
├── tests/test_vaidh.py              # 13 unit, isolation, security & HTTP tests
├── notebookvaidh.ipynb              # Kaggle notebook (Cells 1–53, 76/77 outputs)
├── VAIDH_DATA_ONLY_FOR_RENDER.zip   # Lightweight 14.9 MB data bundle for Render
├── requirements.txt
└── .env.example
```

---

## Run Locally (Zero Pip Installs Required)

```bash
git clone https://github.com/rajeshkumarswain1976/nav_vaidh.git
cd nav_vaidh

# Optional: extract the bundled 14.9 MB data package
python3 -m zipfile -e VAIDH_DATA_ONLY_FOR_RENDER.zip backend_data

# Start server (auto-detects backend_data/VAIDH_APP_DATA)
python3 server.py --port 8080
```

Open **`http://127.0.0.1:8080`** (Welcome) or **`http://127.0.0.1:8080/#overview`** (Workspace).

### Optional Environment Variables (`.env` or Render Dashboard)

| Variable | Default | Purpose |
| --- | --- | --- |
| `VAIDH_HOST` | `127.0.0.1` (`0.0.0.0` on Render) | Bind host |
| `VAIDH_ARTIFACT_ROOT` | `backend_data/VAIDH_APP_DATA` | Path to extracted data bundle |
| `JEV_API_KEY` / `JEV_ENDPOINT` | *(blank — local router active)* | Optional Jev metadata triage |
| `GROQ_API_KEY` | *(blank — optional)* | Optional Groq grounded explanation |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` *(auto-fallbacks if unavailable)* | Groq chat model override |

### Run Automated Tests

```bash
python3 -m unittest discover -s tests -v
```

### Render Deployment Settings

- **Backend Web Service (`nav-vaidh`):**
  - Build: `pip install -r requirements.txt`
  - Start: `python3 -m zipfile -e VAIDH_DATA_ONLY_FOR_RENDER.zip backend_data && python3 server.py --port $PORT`
  - Health Check: `/api/status`
  - Env: `VAIDH_HOST=0.0.0.0`, `VAIDH_ARTIFACT_ROOT=backend_data/VAIDH_APP_DATA`
- **Frontend Static Site (`nav-vaidh-1`):**
  - Build: `mkdir -p dist/assets && cp -r web/* dist/ && cp -r assets/vaidh dist/assets/vaidh`
  - Publish: `dist`

---

## Known Limitations & Documentation

- **Technical Report (2 pages):** [`reports/TECHNICAL_REPORT.pdf`](reports/TECHNICAL_REPORT.pdf)
- **Complete Missing Artefacts Disclosure:** [`MISSING_ARTEFACTS.md`](MISSING_ARTEFACTS.md)
- **Fresh-Copy Reproducibility Report:** [`REPRODUCIBILITY_TEST_REPORT.md`](REPRODUCIBILITY_TEST_REPORT.md)
- **Full Audit & QA Reports:** [`VAIDH_COMPLETE_AUDIT_REPORT.md`](VAIDH_COMPLETE_AUDIT_REPORT.md) · [`VAIDH_FINAL_QA_REPORT.md`](VAIDH_FINAL_QA_REPORT.md) · [`VAIDH_BACKEND_INTEGRATION_REPORT.md`](VAIDH_BACKEND_INTEGRATION_REPORT.md)
- *Key limitations:* Hindi Contract Act page 2 OCR candidate unaccepted (`Review required`); claims `C07–C09` remain `Needs Review`; `B_without_hard_negatives` weights & Tasks 9–12 `.ipynb` notebooks absent from workspace; live neural checkpoint inference requires optional `torch`/`transformers`/`safetensors`/`numpy` (≥2–4 GB RAM).

---

<div align="center">

**VAIDH** · Built for transparent, auditable, matter-isolated legal intelligence.

</div>
