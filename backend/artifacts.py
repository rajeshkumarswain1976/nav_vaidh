"""Startup artifact validator and loader for VAIDH.

Discovers real backend handoff artifacts inside `VAIDH_ARTIFACT_ROOT` without
fabricating missing data, scores, documents, citations, or model metrics.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.config import AppConfig


EXPECTED_ARTIFACTS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "artifact_manifest",
        "label": "Artifact Manifest",
        "category": "Core Contract",
        "required_for": "Startup path resolution and version verification",
        "candidates": ("artifact_manifest.json", "manifest.json", "handoff_manifest.json"),
    },
    {
        "id": "documents",
        "label": "Document Corpus & Versions",
        "category": "Document Intelligence",
        "required_for": "Document table, OCR/NER inspection, page preview, and version lineage",
        "candidates": ("documents.jsonl", "documents.json", "doc_registry.json", "documents_manifest.json"),
    },
    {
        "id": "evidence_registry",
        "label": "Task 9 Evidence Registry",
        "category": "Sources & Audit Trail",
        "required_for": "Unified citations, immutable source resolver, offsets, and provenance exports",
        "candidates": (
            "evidence_registry.jsonl",
            "evidence_registry.json",
            "task9/evidence_registry.jsonl",
            "task9/evidence_registry.json",
            "registry/evidence_registry.jsonl",
        ),
    },
    {
        "id": "retrieval_indexes",
        "label": "BM25 / Dense Retrieval Indexes & Reranker Manifest",
        "category": "Legal Research",
        "required_for": "Corpus retrieval, RRF fusion, and validation-selected reranker (A_all_negatives)",
        "candidates": (
            "index_manifest.json",
            "retrieval/index_manifest.json",
            "retrieval_manifest.json",
            "reranker_manifest.json",
        ),
    },
    {
        "id": "research_outputs",
        "label": "Research Query & Graph Outputs",
        "category": "Legal Research",
        "required_for": "Precomputed query results (including Q10) and source-backed graph edges",
        "candidates": (
            "research_outputs.json",
            "retrieval_outputs.json",
            "task10/research_outputs.json",
            "graph_edges.json",
        ),
    },
    {
        "id": "claim_verification",
        "label": "Claim Verification & Payment Comparison Outputs",
        "category": "Evidence Review",
        "required_for": "Dynamic payment comparison (v1/v2) and nine claim-check verdicts",
        "candidates": (
            "claims.json",
            "claim_verification.json",
            "task10/claims.json",
            "task10/claim_verification.json",
        ),
    },
    {
        "id": "meeting_outputs",
        "label": "Meeting Transcript, 12-Role Predictions & Minutes",
        "category": "Meeting Intelligence",
        "required_for": "Client A meeting transcript spans, role labels, structured minutes, and actions",
        "candidates": (
            "meeting_outputs.json",
            "meetings.json",
            "task10/meeting_outputs.json",
            "task10/minutes.json",
        ),
    },
    {
        "id": "evaluation_report",
        "label": "Task 11 Regression & Evaluation Report",
        "category": "Evaluation & Dependability",
        "required_for": "Recall@5, MRR@5, reranker A/B, classifier metrics, cache benchmark, isolation tests",
        "candidates": (
            "evaluation_report.json",
            "regression_report.json",
            "task11/regression_report.json",
            "task11/evaluation_report.json",
            "metrics.json",
        ),
    },
    {
        "id": "ocr_validation",
        "label": "OCR / Visual Validation Artifact",
        "category": "Document Intelligence",
        "required_for": "Determines whether Hindi Contract Act page 2 clears 'Review required'",
        "candidates": (
            "ocr_validation.json",
            "validation/hindi_contract_act_page2.json",
        ),
    },
)


def _load_structured_file(path: Path) -> Tuple[Optional[Any], Optional[str]]:
    suffix = path.suffix.lower()
    try:
        if suffix == ".json":
            return json.loads(path.read_text(encoding="utf-8")), None
        if suffix == ".jsonl":
            items: List[Any] = []
            for raw_line in path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                items.append(json.loads(line))
            return items, None
        if suffix == ".csv":
            with path.open("r", encoding="utf-8", newline="") as handle:
                return list(csv.DictReader(handle)), None
        return path.read_text(encoding="utf-8"), None
    except Exception as exc:  # pragma: no cover - defensive parse error capture
        return None, f"{type(exc).__name__}: {exc}"


@dataclass
class ArtifactState:
    artifact_id: str
    label: str
    category: str
    required_for: str
    status: str  # "connected" | "missing" | "error"
    relative_path: Optional[str] = None
    record_count: Optional[int] = None
    error: Optional[str] = None
    expected_candidates: List[str] = field(default_factory=list)


@dataclass
class ArtifactStore:
    root: Optional[Path]
    configured: bool
    root_exists: bool
    statuses: List[ArtifactState] = field(default_factory=list)
    data: Dict[str, Any] = field(default_factory=dict)
    startup_warnings: List[str] = field(default_factory=list)

    def get_status_map(self) -> Dict[str, ArtifactState]:
        return {s.artifact_id: s for s in self.statuses}

    def connected_count(self) -> int:
        return sum(1 for s in self.statuses if s.status == "connected")

    def summary(self) -> Dict[str, Any]:
        return {
            "artifact_root_configured": self.configured,
            "artifact_root_exists": self.root_exists,
            "artifact_root_label": (
                self.root.name if (self.root and self.root_exists) else "Not configured"
            ),
            "connected_count": self.connected_count(),
            "total_expected": len(self.statuses),
            "mode": (
                "live_artifacts"
                if self.connected_count() > 0
                else "awaiting_backend_handoff"
            ),
            "warnings": list(self.startup_warnings),
            "artifacts": [
                {
                    "id": s.artifact_id,
                    "label": s.label,
                    "category": s.category,
                    "required_for": s.required_for,
                    "status": s.status,
                    "relative_path": s.relative_path,
                    "record_count": s.record_count,
                    "error": s.error,
                    "expected_candidates": s.expected_candidates,
                }
                for s in self.statuses
            ],
        }


def _count_records(payload: Any) -> Optional[int]:
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict):
        for key in ("records", "items", "documents", "sources", "claims", "results"):
            if isinstance(payload.get(key), list):
                return len(payload[key])
        return len(payload)
    return None


def load_artifacts(config: AppConfig) -> ArtifactStore:
    root = config.artifact_root
    root_exists = bool(root and root.is_dir())
    store = ArtifactStore(
        root=root,
        configured=config.artifact_root_configured,
        root_exists=root_exists,
    )

    if not config.artifact_root_configured:
        store.startup_warnings.append(
            "No VAIDH_ARTIFACT_ROOT configured and no ./artifacts directory found. "
            "Workspace is running in honest awaiting-artifacts mode with zero fabricated data."
        )
    elif not root_exists:
        store.startup_warnings.append(
            "Configured VAIDH_ARTIFACT_ROOT directory does not exist on disk. "
            "Check .env or environment variable VAIDH_ARTIFACT_ROOT."
        )

    for spec in EXPECTED_ARTIFACTS:
        matched_path: Optional[Path] = None
        if root_exists and root is not None:
            for candidate in spec["candidates"]:
                p = (root / candidate).resolve()
                # Ensure candidate cannot escape artifact root via symlinks.
                try:
                    p.relative_to(root)
                except ValueError:
                    continue
                if p.is_file():
                    matched_path = p
                    break

        if matched_path is None:
            store.statuses.append(
                ArtifactState(
                    artifact_id=spec["id"],
                    label=spec["label"],
                    category=spec["category"],
                    required_for=spec["required_for"],
                    status="missing",
                    expected_candidates=list(spec["candidates"]),
                )
            )
            continue

        payload, error = _load_structured_file(matched_path)
        rel = str(matched_path.relative_to(root)) if root else matched_path.name
        if error is not None:
            store.statuses.append(
                ArtifactState(
                    artifact_id=spec["id"],
                    label=spec["label"],
                    category=spec["category"],
                    required_for=spec["required_for"],
                    status="error",
                    relative_path=rel,
                    error=error,
                    expected_candidates=list(spec["candidates"]),
                )
            )
            store.startup_warnings.append(f"Failed to parse artifact '{rel}': {error}")
            continue

        store.data[spec["id"]] = payload
        store.statuses.append(
            ArtifactState(
                artifact_id=spec["id"],
                label=spec["label"],
                category=spec["category"],
                required_for=spec["required_for"],
                status="connected",
                relative_path=rel,
                record_count=_count_records(payload),
                expected_candidates=list(spec["candidates"]),
            )
        )

    return store
