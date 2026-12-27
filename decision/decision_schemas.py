"""Schemas for optional Jev / local decision-intelligence outputs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict


@dataclass
class DecisionOutcome:
    decision_source: str  # "local_only" | "jev_only" | "ensemble"
    model_version: str
    document_id: str
    document_version: str
    document_family: str
    document_type: str
    processing_route: str
    review_priority_score: float
    human_review_required: bool
    status: str  # "Auto-Routed" | "Needs Review"
    confidence: float
    rationale: str
    timestamp_utc: str
    jev_enabled: bool

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
