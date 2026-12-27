# VAIDH — Visual Design & Asset Guide

## Product structure: exactly two pages
1. `Welcome` — landing / product introduction.
2. `Workspace` — one continuous, vertically scrollable page. Do not create separate routes/pages for modules.

## Visual direction
Premium editorial legal-tech. Restrained, calm, precise and spacious. Use the included courtroom, courthouse, law-library, justice-scale, document-desk and boardroom imagery as atmospheric accents—not as wallpaper behind every component.

Palette:
- Midnight navy: `#111C2D`
- Deep slate: `#1B2A40`
- Warm ivory: `#F4F3EF`
- Paper white: `#FFFFFF`
- Muted brass: `#B59A68`
- Muted green: `#527C73`
- Body text: `#273449`
- Secondary text: `#697586`

Typography: refined serif for selected hero/section headlines; clean sans-serif for UI, data and controls. Use consistent spacing, restrained borders and subtle shadows.

## Image mapping
- `01_welcome_courthouse.jpg`: Welcome hero background. Apply a strong navy overlay so white text remains readable.
- `02_documents_law_library.jpg`: Document Intelligence section banner or small editorial image.
- `03_legal_research_evidence_desk.jpg`: Legal Research section visual, preferably a narrow banner or side image.
- `04_courtroom_workspace.jpg`: Workspace overview atmospheric background or section divider.
- `05_claim_verification_justice_scales.jpg`: Evidence Review / claim verification visual.
- `06_legal_reference_open_books.jpg`: Legal Research supporting image or legal library empty state.
- `07_meeting_intelligence_boardroom.jpg`: Meeting Intelligence section visual.
- `08_workspace_architecture_columns.jpg`: Subtle closing / Sources & Audit Trail visual.

## Do not overcrowd
- Use one large hero image only on Welcome.
- In Workspace, use images sparingly: small banners, narrow image strips, or low-opacity backgrounds behind section headers.
- Do not put an image inside every card or table row.
- Do not use the images as backgrounds behind dense tables, document text, citations or forms.
- Maintain generous vertical spacing between sections.
- Keep each section visually distinct through typography, spacing and a small accent image—not heavy panels.
- Use collapsible technical diagnostics and advanced metrics.
- Keep primary workflow content visible; avoid excessive cards, badges and gradients.

## Page 1 — Welcome
- Minimal header: VAIDH wordmark, concise descriptor, Enter Workspace action.
- Hero: courthouse image with dark overlay, headline, short explanatory copy and one primary CTA.
- Three compact capability summaries: Legal Research, Evidence Review, Meeting Intelligence.
- Short evidence-first principles and minimal footer.
- No login, pricing, subscription or account screens.

## Page 2 — Workspace
One page, one scroll container, seven ordered sections:
1. Workspace Overview
2. Document Intelligence
3. Legal Research
4. Evidence Review & Claim Verification
5. Meeting Intelligence & Minutes
6. Evaluation & Dependability
7. Sources & Audit Trail

Use a sticky top header and compact anchor navigation. Anchor links scroll to sections; they must not navigate to separate pages. Keep the active matter selector visible and clear previous matter-specific results when switching clients.

## Required interaction and data behaviour
- Client A, Client B and Public Library scopes must be enforced by backend permissions, not just UI filters.
- Client A current response defaults to v2. Historical v1 citations remain resolvable and show a newer-version notice.
- Petition date remains missing when absent; never infer it.
- Every citation opens the exact original source/version/page or transcript span.
- Claim outcomes show Supported / Unsupported / Needs Review; do not force uncertain labels.
- Meeting action owners and deadlines show “Not stated” when absent.
- Research abstains when evidence is insufficient.
- Graph relationships are shown only when backed by registered source evidence.
- Technical diagnostics, per-class metrics and retrieval traces are collapsed by default.
- No invented demo values. Bind displays to the supplied backend artifacts and report files.

## Accessibility and responsive behaviour
- Maintain readable contrast over imagery with overlays.
- Provide alt text for every image.
- Desktop: use restrained two-column layouts where useful.
- Mobile: collapse to one column; keep tables horizontally scrollable or render compact rows.
- Respect reduced-motion settings. Use only subtle transitions.
