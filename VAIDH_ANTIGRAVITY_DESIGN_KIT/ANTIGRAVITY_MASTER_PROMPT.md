# MASTER PROMPT — BUILD VAIDH TWO-PAGE LEGAL INTELLIGENCE APPLICATION

You are working in the existing VAIDH project repository. Build the production-quality frontend and application integration using the existing backend handoff artifacts. The supplied `VAIDH_ANTIGRAVITY_DESIGN_KIT` folder contains the approved visual assets and design guide. Read `DESIGN_GUIDE.md` before coding and use the images from `assets/`.

## NON-NEGOTIABLE INFORMATION ARCHITECTURE
The user wants EXACTLY TWO main pages:
1. Welcome page.
2. One continuous, vertically scrollable Workspace page.

Do NOT create separate pages/routes for Documents, Legal Research, Evidence Review, Meetings, Evaluation, Sources or Settings. These are sections on the same Workspace page. Anchor navigation may scroll to sections but must not create additional pages.

## PRODUCT PURPOSE
VAIDH is an evidence-grounded legal research and case intelligence application. It supports document processing, legal corpus retrieval, evidence comparison, claim verification, meeting-role classification, structured minutes, source traceability and matter-level privacy. It is not a legal-advice chatbot. It must show uncertainty and abstain when evidence is insufficient.

## FIRST ACTIONS
1. Inspect the complete repository and backend handoff package.
2. Read the application contract, README, artifact manifest if present, Task 11 regression report, Task 9 evidence registry, Task 10 outputs and model/index manifests.
3. Identify actual paths, schemas, available checkpoints, dependencies and missing artifacts.
4. Map every UI field to a real backend field or computation.
5. Do not invent data, paths, results, scores, documents or successful operations.
6. Preserve existing backend outputs and model choices. Do not retrain models merely to build the UI.
7. If an artifact is absent, show a clear unavailable/limited state and log it. Do not silently fabricate a substitute.

## VISUAL DESIGN
Follow `DESIGN_GUIDE.md` exactly:
- Premium editorial legal-tech aesthetic.
- Midnight navy `#111C2D`, deep slate `#1B2A40`, warm ivory `#F4F3EF`, white, muted brass `#B59A68`, muted green `#527C73`.
- Spacious layout, restrained borders, excellent typography and strong contrast.
- Use the supplied courthouse image as the Welcome hero with a dark overlay.
- Use the other legal/courtroom/library/scales/boardroom images sparingly as section accents.
- Never put background images behind dense tables, source passages, forms or document text.
- Avoid crowded dashboards, excessive cards, badges, gradients, animations and decorative charts.
- Use progressive disclosure: advanced diagnostics and technical metrics collapsed by default.
- Responsive desktop and mobile layouts. Provide image alt text and keyboard-accessible controls.

## PAGE 1 — WELCOME
Create:
- Minimal VAIDH header and descriptor.
- Cinematic courthouse hero image with readable dark overlay.
- Headline: “Understand the law. Examine the evidence. Make informed decisions.”
- Concise description of the evidence-grounded workspace.
- One primary CTA: “Enter Workspace”.
- Three compact capability summaries: Legal Research, Evidence Review, Meeting Intelligence.
- Short evidence-first principles and footer.
- No login, pricing, subscription or account flows.

The CTA transitions to the Workspace page state.

## PAGE 2 — ONE CONTINUOUS WORKSPACE
Use one scrollable page with sticky header and compact anchor navigation. Exact section order:

### 1. Workspace Overview
- Matter selector: Client A, Client B, Public Library.
- Shared corpus summary and selected matter summary clearly distinguished.
- Recent activity, document/version status and manual-review notices.
- Never show matter-specific counts as global/shared counts.

### 2. Document Intelligence
- Document list with filename, matter, type, language, version and processing status.
- Filters for type, language and version.
- Document preview in a modal/side panel, not a new page.
- Show extracted text, page-level text, OCR, NER, duplicate aliases and version lineage when available.
- Exact source page navigation.
- Hindi Contract Act page 2 must remain “Review required” unless an accepted OCR/visual validation artifact exists.

### 3. Legal Research
- Search input and example queries, including the petition-derived Q10.
- Filters for court, date, document type, matter scope, retrieval method and optional graph expansion.
- Default to the validation-selected reranker configuration A (`A_all_negatives`) if the artifact confirms it.
- Present evidence-based response, supporting evidence, opposing/limiting evidence, missing information and limitations.
- Each evidence card: title, source ID, matter, document/version, page/offset, passage, rank/score with correct label, open-source action.
- Graph section is optional and only displays source-backed relationships. If no path is verified, say so plainly.
- Collapse BM25, dense, RRF, reranker and graph diagnostics by default.
- Never invent legal holdings or present retrieved text as a definitive legal conclusion.

### 4. Evidence Review & Claim Verification
- Payment comparison for selected matter and selected document versions.
- Client A response v2 is current; v1 remains available historically.
- Petition's missing payment date must remain null/“Not stated”.
- Extract amount/date/status dynamically from source documents; do not hardcode expected answers.
- Show version differences and exact supporting passages.
- Display all nine claim checks with Supported / Unsupported / Needs Review.
- Show source citations, rationale, and review state.
- Keep uncertain claims in Needs Review unless source evidence warrants reclassification.

### 5. Meeting Intelligence & Minutes
- Client A meeting only within Client A scope.
- Show transcript spans and the 12 predicted roles:
  FACT, LEGAL_REFERENCE, LEGAL_INTERPRETATION, DOCUMENT_STATUS, ACTION_ITEM, DECISION, RECOMMENDATION, OPEN_QUESTION, RISK, SCHEDULED_EVENT, DEADLINE, OTHER.
- Show structured minutes: facts, discussions, decisions, required documents, actions, risks and dates.
- Every item links to its transcript evidence.
- Owners and deadlines must be “Not stated” if absent.
- Handle revised/cancelled actions correctly.
- Show model evaluation details in a collapsed panel.

### 6. Evaluation & Dependability
- Retrieval Recall@5 and MRR@5.
- Reranker A/B results and validation-based selection rationale.
- Meeting classifier initial vs fine-tuned metrics and per-class results.
- Claim verification performance.
- Cache benchmark with precise scope; do not call it a general application speedup.
- Matter-isolation checks, version preservation, failure diagnostics.
- Show known limitations clearly.

### 7. Sources & Audit Trail
- Unified evidence registry records.
- Source ID, matter ID, document ID, version ID, page/transcript locator, offsets, visibility and source text.
- Every citation must resolve through the source resolver and permission check.
- Historical citations must open their original immutable version.
- Exports must obey matter scope.

## MATTER SECURITY — CRITICAL
Security must be enforced in backend services, not only in the UI:
- Public records may be shared.
- Client A private documents, meeting transcripts, minutes, derived outputs and caches must never be visible to Client B.
- Client B private data must never be visible to Client A.
- On matter switch, clear all client-specific UI state and reload authorised data.
- Include matter_id, document/version IDs and model/index identity in cache keys.
- Do not treat public_eval meeting data as public client evidence.
- Add regression tests for A→B and B→A switching.

## TECHNICAL IMPLEMENTATION
- Use the existing stack where practical; prefer Streamlit if the backend handoff is already designed for it.
- Keep UI components separate from backend services.
- Reuse existing registry, resolver, BM25, dense index, reranker, graph, claim outputs and meeting model.
- Avoid loading large models repeatedly. Load once and cache safely with matter-aware keys.
- Do not expose absolute Kaggle paths as if they exist locally. Implement configurable artifact-root paths and validate them at startup.
- Use local execution; no paid APIs, external accounts or hosted LLM dependencies.
- Add graceful missing-artifact and model-load failure states.
- Provide requirements, configuration example, README and run instructions.
- Do not claim a feature works until it has been executed and tested.

## DESIGN QUALITY BAR
The Workspace must feel like a single editorial report/workbench that unfolds as the user scrolls:
- A clear title and short section introduction at each section.
- A thin section divider or small image accent, not a large banner every time.
- Consistent content width and vertical rhythm.
- Plenty of whitespace.
- Tables and evidence text remain high-contrast and readable.
- Do not render every dataset record at once; paginate or use controlled expanders.
- Use concise labels and useful empty states.
- No unnecessary sidebar navigation that resembles separate pages.

## TESTS AND DELIVERABLES
Before finishing:
1. Run the app locally.
2. Test welcome → workspace transition.
3. Test all seven anchors and scroll behaviour.
4. Test Client A, Client B and Public Library switching.
5. Test no A-private content appears in B and vice versa.
6. Test current v2 and historical v1 citation resolution.
7. Test source links from research, claims and minutes.
8. Test missing petition date remains missing.
9. Test claim uncertainty and abstention.
10. Test responsive layout and image contrast.
11. Test missing model/index handling.
12. Record any feature that remains unavailable; do not fake completion.

Deliver:
- Working two-page application.
- Clean, maintainable source code.
- `requirements.txt`.
- `.env.example` or equivalent config template if needed.
- README with local setup and run instructions.
- Test results and known limitations.
- No extra pages.

Do not stop after producing a static mockup. Integrate the actual backend artifacts and make the workflows functional. If something in the artifact package is missing or inconsistent, report it precisely and implement a safe, explicit unavailable state rather than guessing.
