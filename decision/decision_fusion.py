"""Decision fusion comparing local-only, Jev-only, and ensemble triage.

Disagreement or insufficient confidence always fails safe to `Needs Review`.
"""

from __future__ import annotations

from typing import Any, Dict

from decision.decision_schemas import DecisionOutcome
from decision.jev_client import JevClient
from decision.local_router import route_document_locally


def evaluate_document_decision(doc_metadata: Dict[str, Any], jev_client: JevClient) -> Dict[str, Any]:
    local_res = route_document_locally(doc_metadata)
    jev_raw = jev_client.evaluate_metadata(doc_metadata)

    if jev_raw is None:
        return {
            "mode": "local_only",
            "jev_status": jev_client.status(),
            "local_only": local_res.to_dict(),
            "jev_only": None,
            "ensemble": local_res.to_dict(),
            "agreement": None,
            "note": "Jev disabled or unavailable; operating safely on deterministic local router.",
        }

    jev_route = str(jev_raw.get("processing_route") or local_res.processing_route)
    jev_priority = float(jev_raw.get("review_priority_score", local_res.review_priority_score))
    jev_review = bool(jev_raw.get("human_review_required", jev_priority >= 0.65))
    jev_conf = float(jev_raw.get("confidence", 0.5))

    disagreement = (jev_route != local_res.processing_route) or (jev_review != local_res.human_review_required)
    low_conf = min(local_res.confidence, jev_conf) < 0.65
    ensemble_review = disagreement or low_conf or local_res.human_review_required or jev_review

    ensemble = DecisionOutcome(
        decision_source="ensemble",
        model_version=f"{local_res.model_version}+{jev_raw.get('model_version', 'jev')}",
        document_id=local_res.document_id,
        document_version=local_res.document_version,
        document_family=local_res.document_family,
        document_type=local_res.document_type,
        processing_route=local_res.processing_route if not disagreement else "manual_triage_queue",
        review_priority_score=round(max(local_res.review_priority_score, jev_priority), 3),
        human_review_required=ensemble_review,
        status="Needs Review" if ensemble_review else "Auto-Routed",
        confidence=round((local_res.confidence + jev_conf) / 2.0, 3),
        rationale=(
            "Local and Jev disagreed or confidence was below threshold; routed to Needs Review."
            if (disagreement or low_conf)
            else "Local router and Jev agreed."
        ),
        timestamp_utc=DecisionOutcome.now_iso(),
        jev_enabled=True,
    )

    return {
        "mode": "ensemble",
        "jev_status": jev_client.status(),
        "local_only": local_res.to_dict(),
        "jev_only": jev_raw,
        "ensemble": ensemble.to_dict(),
        "agreement": not disagreement,
    }
