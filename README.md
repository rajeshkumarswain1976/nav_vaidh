# VAIDH — Two-Page Legal Intelligence Workspace

VAIDH is an evidence-grounded legal research and case intelligence application with **strictly two main pages**:

1. **Welcome Page** — Editorial introduction, courthouse hero imagery, three core capability summaries, evidence-first principles, and a single primary CTA to enter the workspace.
2. **Workspace Page** — One continuous, vertically scrollable workbench with sticky header, active matter selector (`Client A`, `Client B`, `Public Library`), compact anchor navigation, and seven ordered sections:
   1. Workspace Overview
   2. Document Intelligence
   3. Legal Research
   4. Evidence Review & Claim Verification
   5. Meeting Intelligence & Minutes
   6. Evaluation & Dependability
   7. Sources & Audit Trail

## Visual Assets (`assets/vaidh/`)

All eight images from `VAIDH_ANTIGRAVITY_DESIGN_KIT.zip` are preserved unmodified under `assets/vaidh/` and mapped sparingly as editorial accents (never behind dense tables, forms, or document passages):

| Asset | Section | Placement |
| --- | --- | --- |
| `01_welcome_courthouse.jpg` | Welcome Page Hero | Atmospheric right-weighted hero with midnight navy scrim |
| `08_workspace_architecture_columns.jpg` | 1. Workspace Overview | Compact subtle header accent |
| `02_documents_law_library.jpg` | 2. Document Intelligence | Compact editorial side visual |
| `03_legal_research_evidence_desk.jpg` | 3. Legal Research | Compact editorial side visual |
| `05_claim_verification_justice_scales.jpg` | 4. Evidence Review & Claim Verification | Compact editorial side visual |
| `07_meeting_intelligence_boardroom.jpg` | 5. Meeting Intelligence & Minutes | Compact editorial side visual |
| `04_courtroom_workspace.jpg` | 6. Evaluation & Dependability | Subtle dark-overlay section divider strip |
| `06_legal_reference_open_books.jpg` | 7. Sources & Audit Trail | Compact editorial side visual |

## Running Locally

No external packages are required — the server runs on Python 3.9+ standard library:

```bash
python3 server.py
```

Open `http://127.0.0.1:8080` in your browser.

To connect existing VAIDH backend handoff artifacts (Task 9 evidence registry, Task 10 outputs, Task 11 regression report, document corpus, retrieval manifests, OCR validation), copy `.env.example` to `.env` and set `VAIDH_ARTIFACT_ROOT`, or pass it directly:

```bash
python3 server.py --artifact-root /path/to/vaidh_handoff_artifacts --port 8080
```

## Artifact Readiness Status

When this workspace was initialized, it contained only `VAIDH_ANTIGRAVITY_DESIGN_KIT.zip`. The backend handoff artifacts (indexes, models, Task 9 registry, Task 10 outputs, Task 11 regression report, Client A/B documents, and meeting transcripts) were not present in the workspace.

Accordingly, VAIDH boots in honest **awaiting-artifacts mode** with zero fabricated data, fake citations, or simulated metrics, and exposes the exact startup manifest under **Workspace Overview → Startup artifact validation & connection manifest**.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Security & Data Invariants

- Backend-enforced matter isolation for `client_a`, `client_b`, and `public`.
- `public_eval` meeting records are excluded from public client evidence.
- Cache keys include `matter_id`, `document_id`, `version_id`, `index_id`, and `model_id`.
- Switching matters clears client-specific UI state immediately before fetching authorized data.
- Missing petition payment dates stay `Not stated`; uncertain claims stay `Needs Review`.
- Hindi Contract Act page 2 remains `Review required` unless an accepted OCR/visual validation artifact is provided.
- Client A defaults to `v2` while preserving immutable historical `v1` citations with a newer-version notice.
