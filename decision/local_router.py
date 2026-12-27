"""Deterministic local Python routing baseline for document triage."""

from __future__ import annotations

from typing import Dict, Any

from decision.decision_schemas import DecisionOutcome


def route_document_locally(doc_metadata: Dict[str, Any]) -> DecisionOutcome:
    doc_id = str(doc_metadata.get("document_id") or "unknown")
    ver = str(doc_metadata.get("version_id") or "v1")
    filename = str(doc_metadata.get("filename") or doc_metadata.get("title") or "").lower()
    doc_type = str(doc_metadata.get("doc_type") or doc_metadata.get("document_type") or "unknown").lower()
    lang = str(doc_metadata.get("language") or "en").lower()
    quality = str(doc_metadata.get("native_quality") or "").lower()
    needs_ocr_review = bool(doc_metadata.get("review_required")) or ("hindi" in filename and "contract" in filename)

    if doc_type in ("statute", "act") or "statute" in filename:
        family, route = "legislation", "statute_reference_pipeline"
    elif doc_type in ("judgment", "order") or doc_id.startswith("sc-") or doc_id.startswith("hc-"):
        family, route = "case_law", "legal_corpus_index_pipeline"
    elif "petition" in filename or "response" in filename:
        family, route = "pleading", "evidence_comparison_pipeline"
    elif "meeting" in filename or "transcript" in filename:
        family, route = "meeting_transcript", "meeting_12_role_pipeline"
    else:
        family, route = "general_legal", "standard_extraction_pipeline"

    priority = 0.35
    reasons = ["Deterministic metadata/quality routing baseline."]
    if needs_ocr_review:
        priority = 0.92
        reasons.append("OCR/visual review flag active.")
    elif lang == "hi":
        priority = max(priority, 0.72)
        reasons.append("Non-English Devanagari document receives elevated review priority.")
    elif quality and quality not in ("good", "high", "clean"):
        priority = max(priority, 0.78)
        reasons.append(f"Extraction quality noted as '{quality}'.")
    elif family == "pleading":
        priority = max(priority, 0.68)
        reasons.append("Private pleading routed for claim/payment verification.")

    human_review = priority >= 0.65 or needs_ocr_review
    status = "Needs Review" if human_review else "Auto-Routed"
    confidence = 0.9 if needs_ocr_review else (0.78 if family != "general_legal" else 0.52)

    return DecisionOutcome(
        decision_source="local_only",
        model_version="vaidh-local-router-1.0",
        document_id=doc_id,
        document_version=ver,
        document_family=family,
        document_type=doc_type,
        processing_route=route,
        review_priority_score=round(priority, 3),
        human_review_required=human_review,
        status=status,
        confidence=confidence,
        rationale=" ".join(reasons),
        timestamp_utc=DecisionOutcome.now_iso(),
        jev_enabled=False,
    )
