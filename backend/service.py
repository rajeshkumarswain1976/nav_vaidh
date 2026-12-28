"""VAIDH backend service layer.

Automatically connects to the real `VAIDH_APP_DATA` v1.0.0 handoff bundle
when present via `HandoffBundle`, preserving strict matter isolation and all
semantic invariants from `APP_CONTRACT.json`. Falls back cleanly to the
generic `ArtifactStore` loader (including honest awaiting-artifacts mode) when
pointed at an empty or custom artifact directory.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.access_control import (
    MATTER_DESCRIPTIONS,
    MATTER_LABELS,
    VALID_MATTERS,
    MatterAccessError,
    MatterCacheKey,
    ScopedCache,
    assert_record_allowed,
    filter_authorized_records,
    is_record_allowed,
    normalize_matter,
    record_matter_tag,
)
from backend.artifacts import ArtifactStore, load_artifacts
from backend.config import AppConfig
from backend.groq_client import GroqClient
from backend.handoff_store import HandoffBundle
from decision.decision_fusion import evaluate_document_decision
from decision.jev_client import JevClient


MEETING_ROLES: Tuple[str, ...] = (
    "OTHER",
    "FACT",
    "LEGAL_REFERENCE",
    "LEGAL_INTERPRETATION",
    "DOCUMENT_STATUS",
    "ACTION_ITEM",
    "DECISION",
    "RECOMMENDATION",
    "OPEN_QUESTION",
    "RISK",
    "SCHEDULED_EVENT",
    "DEADLINE",
)

ASSET_MAP: List[Dict[str, str]] = [
    {"filename": "01_welcome_courthouse.jpg", "section": "Welcome Page Hero", "role": "Primary hero atmospheric background with dark midnight navy overlay"},
    {"filename": "08_workspace_architecture_columns.jpg", "section": "Workspace Overview", "role": "Subtle architectural editorial accent beside section header"},
    {"filename": "02_documents_law_library.jpg", "section": "Document Intelligence", "role": "Compact law library editorial visual"},
    {"filename": "03_legal_research_evidence_desk.jpg", "section": "Legal Research", "role": "Compact legal evidence desk visual"},
    {"filename": "05_claim_verification_justice_scales.jpg", "section": "Evidence Review & Claim Verification", "role": "Compact justice scales editorial visual"},
    {"filename": "07_meeting_intelligence_boardroom.jpg", "section": "Meeting Intelligence & Minutes", "role": "Compact boardroom editorial visual"},
    {"filename": "04_courtroom_workspace.jpg", "section": "Evaluation & Dependability", "role": "Subtle atmospheric courtroom divider above section header"},
    {"filename": "06_legal_reference_open_books.jpg", "section": "Sources & Audit Trail", "role": "Compact open law books visual and empty-state accent"},
]


def _extract_list(payload: Any, *keys: str) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in keys:
            val = payload.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]
    return []


def _text_matches(haystack: Any, needle: str) -> bool:
    if not needle:
        return True
    return needle.lower() in str(haystack or "").lower()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _select_preferred_version(matches: List[Dict[str, Any]], matter: str, requested_version: Optional[str]) -> Optional[Dict[str, Any]]:
    if not matches:
        return None
    if requested_version:
        for item in matches:
            if str(item.get("version_id") or item.get("version") or "").lower() == requested_version.lower():
                return item
        return None
    if matter == "client_a":
        for item in matches:
            ver = str(item.get("version_id") or item.get("version") or "").lower()
            if ver in ("v2", "2", "2.0"):
                return item
    return matches[0]


def _canonical_matter(raw_matter: str) -> str:
    low = (raw_matter or "").strip().lower().replace("_", "-")
    if low in ("matter-a", "client-a"):
        return "client_a"
    if low in ("matter-b", "client-b"):
        return "client_b"
    if low in ("public", "shared", "shared-public"):
        return "public"
    return raw_matter


class VaidhService:
    """Thread-safe backend façade for the VAIDH two-page application."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.jev = JevClient(config)
        self.groq = GroqClient()
        self.cache = ScopedCache()
        self._audit_lock = threading.Lock()
        self._audit_events: List[Dict[str, Any]] = []
        self.bundle: HandoffBundle = HandoffBundle(config.artifact_root)
        self.store: ArtifactStore = load_artifacts(config)
        mode = "live_handoff_bundle" if self.bundle.is_handoff else self.store.summary()["mode"]
        self._record_audit("system", "startup", "system", f"Mode: {mode}")

    def reload_artifacts(self) -> Dict[str, Any]:
        self.bundle = HandoffBundle(self.config.artifact_root)
        self.store = load_artifacts(self.config)
        self.cache.clear_all()
        self._record_audit("system", "reload_artifacts", "system", f"handoff={self.bundle.is_handoff}")
        return self.get_system_status()

    def _record_audit(self, matter_id: str, action: str, target: str, detail: str) -> None:
        with self._audit_lock:
            self._audit_events.append(
                {
                    "timestamp": _utc_now_iso(),
                    "matter_id": matter_id,
                    "action": action,
                    "target": target,
                    "detail": detail,
                }
            )
            if len(self._audit_events) > 250:
                self._audit_events = self._audit_events[-250:]

    def _hindi_page2_accepted(self) -> bool:
        if self.bundle.is_handoff and self.bundle.hindi_review:
            return not bool(self.bundle.hindi_review.get("manual_visual_review_required", True))
        payload = self.store.data.get("ocr_validation")
        if not isinstance(payload, dict):
            return False
        status = str(payload.get("hindi_contract_act_page_2_status") or payload.get("status") or "").lower()
        return status in ("accepted", "verified", "approved")

    def _default_reranker_label(self) -> str:
        if self.bundle.is_handoff:
            return str(self.bundle.contract.get("models", {}).get("selected_reranker_configuration") or "A_all_negatives")
        manifest = self.store.data.get("retrieval_indexes")
        if isinstance(manifest, dict):
            selected = manifest.get("selected_reranker") or manifest.get("default_reranker")
            if isinstance(selected, str) and selected.strip():
                return selected.strip()
        return self.config.default_reranker_config

    def _apply_doc_policy_flags(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        enriched = dict(doc)
        filename = str(enriched.get("filename") or enriched.get("title") or "").lower()
        lang = str(enriched.get("language") or "").lower()
        is_hindi_contract = (
            ("hindi" in filename and "contract" in filename)
            or "statute_contract_source_hi" in filename
            or (lang == "hi" and "contract" in filename)
        )
        if is_hindi_contract and not self._hindi_page2_accepted():
            enriched["page_2_review_status"] = "Review required"
            enriched["review_notice"] = (
                "Hindi Contract Act page 2 remains 'Review required' until its OCR candidate "
                "has been visually compared with the original page and explicitly accepted."
            )
        version = str(enriched.get("version_id") or enriched.get("version") or "").lower()
        if record_matter_tag(enriched) == "client_a" and version in ("v1", "1", "1.0"):
            enriched["newer_version_notice"] = (
                "Historical v1 citation. Client A current response defaults to v2; "
                "v1 remains immutable and resolvable."
            )
        return enriched

    # ------------------------------------------------------------------
    # Matter-scoped Handoff helpers (never combine A and B!)
    # ------------------------------------------------------------------
    def _handoff_registry_for(self, matter: str) -> List[Dict[str, Any]]:
        if matter == "client_a":
            return self.bundle.matter_a_registry + self.bundle.public_registry
        if matter == "client_b":
            return self.bundle.matter_b_registry + self.bundle.public_registry
        return self.bundle.public_registry

    def _handoff_pdf_pages_for(self, matter: str) -> List[Dict[str, Any]]:
        if matter == "client_a":
            return self.bundle.matter_a_pdf_pages + self.bundle.public_pdf_pages
        if matter == "client_b":
            return self.bundle.matter_b_pdf_pages + self.bundle.public_pdf_pages
        return self.bundle.public_pdf_pages

    def _handoff_entities_for(self, matter: str) -> List[Dict[str, Any]]:
        if matter == "client_a":
            return self.bundle.matter_a_entities + self.bundle.public_entities
        if matter == "client_b":
            return self.bundle.matter_b_entities + self.bundle.public_entities
        return self.bundle.public_entities

    def _build_handoff_doc_rows(self, matter: str) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        dup = self.bundle.duplicate_report or {}
        dup_orig = Path(str(dup.get("original_path") or "")).name.lower()
        dup_alias = Path(str(dup.get("alias_path") or "")).name

        # Group PDF pages by (matter_id, document_id, version_id)
        grouped: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
        for page_row in self._handoff_pdf_pages_for(matter):
            m_norm = _canonical_matter(str(page_row.get("matter_id") or "public"))
            doc_id = str(page_row.get("document_id") or "")
            ver_id = str(page_row.get("version_id") or "v1")
            grouped.setdefault((m_norm, doc_id, ver_id), []).append(page_row)

        entities = self._handoff_entities_for(matter)
        ent_by_doc_ver: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        for e in entities:
            ent_by_doc_ver.setdefault((str(e.get("document_id") or ""), str(e.get("version_id") or "v1")), []).append(e)

        for (m_norm, doc_id, ver_id), pages in sorted(grouped.items()):
            pages.sort(key=lambda r: int(r.get("page") or 1))
            first = pages[0]
            rel_path = str(first.get("relative_path") or "")
            bname = Path(rel_path).name or doc_id
            has_pdf = (m_norm, doc_id, ver_id) in self.bundle.pdf_paths
            is_hindi_statute = "statute_contract_source_hi" in bname.lower()
            aliases = [dup_alias] if (dup_orig and bname.lower() == dup_orig and dup_alias) else []
            doc_ents = ent_by_doc_ver.get((doc_id, ver_id), [])
            status_val = "Review required" if (is_hindi_statute and not self._hindi_page2_accepted()) else "Processed PDF"
            entry: Dict[str, Any] = {
                "document_id": doc_id,
                "filename": bname,
                "title": bname,
                "matter_id": m_norm,
                "doc_type": "statute" if "statute" in bname.lower() else ("scan_ocr" if "ocr" in bname.lower() else "pleading"),
                "language": str(first.get("language") or "en"),
                "version_id": ver_id,
                "processing_status": status_val,
                "has_pdf": has_pdf,
                "page_count": len(pages),
                "text_sha256": first.get("text_sha256"),
                "aliases": aliases,
                "entity_count": len(doc_ents),
                "entities": doc_ents,
                "source_id": first.get("source_id"),
                "native_quality": first.get("native_quality"),
                "is_corpus_doc": False,
                "pages": [
                    {
                        "page_number": int(p.get("page") or idx + 1),
                        "text": p.get("text") or "",
                        "extraction_method": p.get("extraction_method") or "native",
                        "native_quality": p.get("native_quality"),
                        "ocr": p.get("ocr"),
                        "text_sha256": p.get("text_sha256"),
                        "source_id": p.get("source_id"),
                    }
                    for idx, p in enumerate(pages)
                ],
                "available_versions": sorted({
                    str(v) for (mk, dk, v) in grouped.keys() if mk == m_norm and dk == doc_id
                }),
            }
            if is_hindi_statute and self.bundle.hindi_review:
                entry["hindi_page2_review"] = {
                    **self.bundle.hindi_review,
                    "native_text": self.bundle.hindi_native_text,
                    "ocr_candidate_text": self.bundle.hindi_ocr_candidate_text,
                }
            rows.append(self._apply_doc_policy_flags(entry))

        # Shared public corpus documents (244 judgments/statutes)
        for cdoc in self.bundle.public_docs:
            rows.append(
                {
                    "document_id": str(cdoc.get("document_id") or ""),
                    "filename": str(cdoc.get("title") or cdoc.get("document_id") or ""),
                    "title": str(cdoc.get("title") or ""),
                    "matter_id": "public",
                    "doc_type": str(cdoc.get("document_type") or "judgment"),
                    "court": cdoc.get("court"),
                    "decision_date": cdoc.get("decision_date"),
                    "citations": cdoc.get("citations"),
                    "bench": cdoc.get("bench"),
                    "language": str(cdoc.get("language") or "en"),
                    "version_id": "v1",
                    "processing_status": "Indexed corpus",
                    "has_pdf": False,
                    "page_count": 1,
                    "word_count": cdoc.get("word_count"),
                    "text_sha256": cdoc.get("text_sha256"),
                    "aliases": [],
                    "entity_count": 0,
                    "entities": [],
                    "is_corpus_doc": True,
                }
            )
        return rows

    # ------------------------------------------------------------------
    # System / Metadata
    # ------------------------------------------------------------------
    def get_system_status(self) -> Dict[str, Any]:
        if self.bundle.is_handoff:
            statuses = self.bundle.artefact_statuses()
            connected = sum(1 for s in statuses if s["status"] == "connected")
            artifact_status = {
                "artifact_root_configured": True,
                "artifact_root_exists": True,
                "artifact_root_label": self.config.artifact_root.name if self.config.artifact_root else "VAIDH_APP_DATA",
                "connected_count": connected,
                "total_expected": len(statuses),
                "mode": "live_handoff_bundle",
                "load_ms": self.bundle.load_ms,
                "warnings": list(self.bundle.startup_warnings),
                "artifacts": statuses,
                "bundle_version": self.bundle.contract.get("bundle_version"),
                "release_status": self.bundle.contract.get("release_status"),
            }
            reranker_confirmed = True
        else:
            artifact_status = self.store.summary()
            reranker_confirmed = isinstance(self.store.data.get("retrieval_indexes"), dict)

        return {
            "application": "VAIDH",
            "page_count": 2,
            "workspace_sections": [
                {"id": "overview", "title": "Workspace Overview"},
                {"id": "documents", "title": "Document Intelligence"},
                {"id": "research", "title": "Legal Research"},
                {"id": "evidence", "title": "Evidence Review & Claim Verification"},
                {"id": "meetings", "title": "Meeting Intelligence & Minutes"},
                {"id": "evaluation", "title": "Evaluation & Dependability"},
                {"id": "sources", "title": "Sources & Audit Trail"},
            ],
            "matters": [{"id": m, "label": MATTER_LABELS[m], "description": MATTER_DESCRIPTIONS[m]} for m in VALID_MATTERS],
            "default_matter": self.config.default_matter,
            "default_reranker": self._default_reranker_label(),
            "reranker_confirmed_by_artifact": reranker_confirmed,
            "hindi_contract_act_page_2_accepted": self._hindi_page2_accepted(),
            "ml_runtime": self.bundle.ml_runtime,
            "jev_status": self.jev.status(),
            "groq_status": self.groq.status(),
            "assets": ASSET_MAP,
            "artifact_status": artifact_status,
            "cache_counts_by_matter": self.cache.stats(),
        }

    # ------------------------------------------------------------------
    # 1. Workspace Overview
    # ------------------------------------------------------------------
    def get_overview(self, matter_id: str) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        self._record_audit(matter, "view_overview", matter, "Loaded workspace overview")

        with self._audit_lock:
            scoped_activity = [e for e in self._audit_events if e["matter_id"] in ("system", matter)][-12:]
        scoped_activity.reverse()

        if self.bundle.is_handoff:
            pub_pdf_docs = len({(p.get("document_id"), p.get("version_id")) for p in self.bundle.public_pdf_pages})
            pub_docs_total = len(self.bundle.public_docs) + pub_pdf_docs
            pub_sources_total = len(self.bundle.public_registry)
            if matter == "client_a":
                priv_docs = len({(p.get("document_id"), p.get("version_id")) for p in self.bundle.matter_a_pdf_pages})
                priv_sources = len(self.bundle.matter_a_registry)
            elif matter == "client_b":
                priv_docs = len({(p.get("document_id"), p.get("version_id")) for p in self.bundle.matter_b_pdf_pages})
                priv_sources = len(self.bundle.matter_b_registry)
            else:
                priv_docs = None
                priv_sources = 0

            notices: List[Dict[str, str]] = []
            if not self._hindi_page2_accepted():
                conf = (self.bundle.hindi_review or {}).get("ocr_confidence")
                conf_str = f" (OCR confidence: {conf:.3f})" if isinstance(conf, (int, float)) else ""
                notices.append({
                    "severity": "review",
                    "title": "Hindi Contract Act — Page 2 OCR Review Required",
                    "detail": f"Unaccepted OCR candidate available{conf_str}. Native extraction remains canonical until visually verified.",
                })
            if matter == "client_a":
                notices.append({
                    "severity": "info",
                    "title": "Client A Active Version: Response v2 (v1 Immutable)",
                    "detail": "Petition payment date remains missing / 'Not stated'. Invoice due date 15 March 2026 is not a payment receipt date. Claims C07–C09 remain Needs Review.",
                })
            if not self.bundle.ml_runtime["neural_inference_ready"]:
                notices.append({
                    "severity": "pending",
                    "title": "Live Neural Checkpoints Require Optional ML Packages",
                    "detail": "BM25 (9,401 passages), graph traversal (52 edges), PDF previews, Q01–Q10 exported rankings, claims, and meeting minutes are live now. Install torch/transformers/safetensors/numpy for live E5/reranker/classifier inference.",
                })
            statuses = self.bundle.artefact_statuses()
            return {
                "matter_id": matter,
                "matter_label": MATTER_LABELS[matter],
                "matter_description": MATTER_DESCRIPTIONS[matter],
                "artifacts_connected": sum(1 for s in statuses if s["status"] == "connected"),
                "artifacts_total": len(statuses),
                "shared_corpus": {
                    "available": True,
                    "document_count": pub_docs_total,
                    "source_count": pub_sources_total,
                },
                "selected_matter": {
                    "available": True,
                    "is_public_only": matter == "public",
                    "private_document_count": priv_docs,
                    "private_source_count": priv_sources if matter != "public" else None,
                    "authorized_source_count": pub_sources_total + (priv_sources or 0),
                },
                "version_policy": {
                    "default_version": "v2" if matter == "client_a" else None,
                    "historical_preserved": True,
                    "public_eval_excluded_from_public_evidence": True,
                },
                "manual_review_notices": notices,
                "recent_activity": scoped_activity,
            }

        # Fallback generic ArtifactStore path
        raw_docs = _extract_list(self.store.data.get("documents"), "documents", "records", "items")
        raw_sources = _extract_list(self.store.data.get("evidence_registry"), "records", "sources", "items")
        docs_connected = self.store.get_status_map()["documents"].status == "connected"
        sources_connected = self.store.get_status_map()["evidence_registry"].status == "connected"
        public_docs = [d for d in raw_docs if record_matter_tag(d) in ("public", "shared")]
        private_docs = [d for d in raw_docs if record_matter_tag(d) == matter and matter != "public"]
        authorized_sources = filter_authorized_records(matter, raw_sources)
        public_sources = [s for s in raw_sources if record_matter_tag(s) in ("public", "shared")]
        private_sources = [s for s in raw_sources if record_matter_tag(s) == matter and matter != "public"]

        manual_notices = []
        if not self._hindi_page2_accepted():
            manual_notices.append({"severity": "review", "title": "Hindi Contract Act — Page 2 OCR Review Required", "detail": "No accepted OCR/visual validation artifact is present. Page 2 remains marked 'Review required'."})
        if not docs_connected or not sources_connected:
            manual_notices.append({"severity": "pending", "title": "Backend Handoff Artifacts Pending", "detail": "Document corpora, Task 9 evidence registry, Task 10 outputs, and Task 11 regression report were not found in the workspace. Counts remain unset rather than fabricated."})
        if matter == "client_a":
            manual_notices.append({"severity": "info", "title": "Client A Version Policy Active", "detail": "When response artifacts are connected, Client A defaults to v2 while preserving immutable historical v1 citations with a newer-version notice."})

        return {
            "matter_id": matter,
            "matter_label": MATTER_LABELS[matter],
            "matter_description": MATTER_DESCRIPTIONS[matter],
            "artifacts_connected": self.store.connected_count(),
            "artifacts_total": len(self.store.statuses),
            "shared_corpus": {
                "available": docs_connected or sources_connected,
                "document_count": len(public_docs) if docs_connected else None,
                "source_count": len(public_sources) if sources_connected else None,
            },
            "selected_matter": {
                "available": docs_connected or sources_connected,
                "is_public_only": matter == "public",
                "private_document_count": len(private_docs) if (docs_connected and matter != "public") else None,
                "private_source_count": len(private_sources) if (sources_connected and matter != "public") else None,
                "authorized_source_count": len(authorized_sources) if sources_connected else None,
            },
            "version_policy": {"default_version": "v2" if matter == "client_a" else None, "historical_preserved": True, "public_eval_excluded_from_public_evidence": True},
            "manual_review_notices": manual_notices,
            "recent_activity": scoped_activity,
        }

    # ------------------------------------------------------------------
    # 2. Document Intelligence
    # ------------------------------------------------------------------
    def get_documents(
        self,
        matter_id: str,
        doc_type: str = "",
        language: str = "",
        version: str = "",
        query: str = "",
        limit: int = 80,
    ) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        if self.bundle.is_handoff:
            all_docs = self._build_handoff_doc_rows(matter)
            all_types = sorted({str(d.get("doc_type") or "") for d in all_docs if d.get("doc_type")})
            all_langs = sorted({str(d.get("language") or "") for d in all_docs if d.get("language")})
            all_vers = sorted({str(d.get("version_id") or "") for d in all_docs if d.get("version_id")})
            filtered = []
            for doc in all_docs:
                if doc_type and str(doc.get("doc_type") or "").lower() != doc_type.lower():
                    continue
                if language and str(doc.get("language") or "").lower() != language.lower():
                    continue
                if version and str(doc.get("version_id") or "").lower() != version.lower():
                    continue
                if query and not (
                    _text_matches(doc.get("filename"), query)
                    or _text_matches(doc.get("title"), query)
                    or _text_matches(doc.get("document_id"), query)
                ):
                    continue
                # Omit bulky `pages`/`entities` arrays from table listing payload
                slim = {k: v for k, v in doc.items() if k not in ("pages", "entities", "hindi_page2_review")}
                filtered.append(slim)
            safe_limit = max(1, min(limit, 300))
            return {
                "matter_id": matter,
                "status": "connected",
                "documents": filtered[:safe_limit],
                "total_matched": len(filtered),
                "total_authorized": len(all_docs),
                "duplicate_report": self.bundle.duplicate_report,
                "facets": {"types": all_types, "languages": all_langs, "versions": all_vers},
                "hindi_contract_act_page_2_status": "Accepted" if self._hindi_page2_accepted() else "Review required",
            }

        status = self.store.get_status_map()["documents"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "reason": "Document corpus artifact is not connected in VAIDH_ARTIFACT_ROOT. No placeholder or fabricated documents are displayed.",
                "expected_artifacts": status.expected_candidates,
                "documents": [],
                "facets": {"types": [], "languages": [], "versions": []},
                "hindi_contract_act_page_2_status": "Accepted" if self._hindi_page2_accepted() else "Review required",
            }

        raw_docs = _extract_list(self.store.data.get("documents"), "documents", "records", "items")
        authorized = filter_authorized_records(matter, raw_docs)
        all_types = sorted({str(d.get("doc_type") or d.get("type") or "") for d in authorized if d.get("doc_type") or d.get("type")})
        all_langs = sorted({str(d.get("language") or "") for d in authorized if d.get("language")})
        all_vers = sorted({str(d.get("version_id") or d.get("version") or "") for d in authorized if d.get("version_id") or d.get("version")})
        filtered = []
        for doc in authorized:
            if doc_type and str(doc.get("doc_type") or doc.get("type") or "").lower() != doc_type.lower():
                continue
            if language and str(doc.get("language") or "").lower() != language.lower():
                continue
            if version and str(doc.get("version_id") or doc.get("version") or "").lower() != version.lower():
                continue
            if query and not (_text_matches(doc.get("filename"), query) or _text_matches(doc.get("title"), query) or _text_matches(doc.get("document_id"), query)):
                continue
            filtered.append(self._apply_doc_policy_flags(doc))
        return {
            "matter_id": matter,
            "status": "connected",
            "documents": filtered,
            "total_authorized": len(authorized),
            "facets": {"types": all_types, "languages": all_langs, "versions": all_vers},
            "hindi_contract_act_page_2_status": "Accepted" if self._hindi_page2_accepted() else "Review required",
        }

    def get_document_detail(self, matter_id: str, document_id: str, version_id: Optional[str] = None) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        if self.bundle.is_handoff:
            # First search authorized scope; if missing, check other matters ONLY to raise 403 + audit!
            auth_docs = self._build_handoff_doc_rows(matter)
            matches = [d for d in auth_docs if str(d.get("document_id") or "") == document_id]
            target = _select_preferred_version(matches, matter, version_id)
            if target is not None:
                if target.get("is_corpus_doc"):
                    # Hydrate full corpus text from public_docs
                    for cdoc in self.bundle.public_docs:
                        if str(cdoc.get("document_id") or "") == document_id:
                            target = dict(target)
                            target["extracted_text"] = cdoc.get("text") or ""
                            break
                resolved_ver = str(target.get("version_id") or "v1")
                self._record_audit(matter, "preview_document", document_id, f"version={resolved_ver}")
                return {"matter_id": matter, "status": "connected", "document": target}

            # Check whether this document exists in another private matter (fail closed with 403)
            for other in ("client_a", "client_b"):
                if other == matter:
                    continue
                other_pages = self.bundle.matter_a_pdf_pages if other == "client_a" else self.bundle.matter_b_pdf_pages
                if any(str(p.get("document_id") or "") == document_id for p in other_pages):
                    self._record_audit(matter, "access_denied", document_id, f"Cross-matter document preview blocked ({other})")
                    raise MatterAccessError(f"Access denied: document '{document_id}' belongs to '{other}' and cannot be accessed under '{matter}'.")
            return {"matter_id": matter, "status": "not_found", "document": None}

        status = self.store.get_status_map()["documents"]
        if status.status != "connected":
            return {"matter_id": matter, "status": "unavailable", "reason": "Document corpus artifact is not connected."}
        raw_docs = _extract_list(self.store.data.get("documents"), "documents", "records", "items")
        matches = [d for d in raw_docs if str(d.get("document_id") or d.get("id") or "") == document_id]
        target = _select_preferred_version(matches, matter, version_id)
        if target is None:
            return {"matter_id": matter, "status": "not_found", "document": None}
        try:
            assert_record_allowed(matter, target, resource_label=f"document '{document_id}'")
        except MatterAccessError:
            self._record_audit(matter, "access_denied", document_id, "Cross-matter document preview blocked")
            raise
        resolved_ver = str(target.get("version_id") or target.get("version") or "unspecified")
        self._record_audit(matter, "preview_document", document_id, f"version={resolved_ver}")
        return {"matter_id": matter, "status": "connected", "document": self._apply_doc_policy_flags(target)}

    def get_pdf_file(self, matter_id: str, document_id: str, version_id: Optional[str] = None) -> Tuple[Path, str]:
        """Resolve an authorized original PDF file path with strict matter RBAC."""
        matter = normalize_matter(matter_id)
        if not self.bundle.is_handoff:
            raise FileNotFoundError("PDF source files require the VAIDH_APP_DATA handoff bundle.")
        allowed_scopes = ["public"] if matter == "public" else [matter, "public"]
        candidates: List[Tuple[str, str, Path]] = []
        for (mk, dk, vk), path in self.bundle.pdf_paths.items():
            if dk == document_id and mk in allowed_scopes:
                candidates.append((mk, vk, path))
        if candidates:
            chosen = None
            if version_id:
                for mk, vk, path in candidates:
                    if vk.lower() == version_id.lower():
                        chosen = (mk, vk, path)
                        break
            elif matter == "client_a":
                for mk, vk, path in candidates:
                    if vk.lower() == "v2":
                        chosen = (mk, vk, path)
                        break
            if chosen is None:
                chosen = candidates[0]
            self._record_audit(matter, "open_pdf", document_id, f"version={chosen[1]}")
            return chosen[2], chosen[2].name

        # Deny cleanly if PDF exists inside another client's private matter
        for (mk, dk, _vk) in self.bundle.pdf_paths.keys():
            if dk == document_id and mk not in allowed_scopes:
                self._record_audit(matter, "access_denied", document_id, f"Cross-matter PDF access blocked ({mk})")
                raise MatterAccessError(f"Access denied: PDF '{document_id}' belongs to '{mk}' and cannot be accessed under '{matter}'.")
        raise FileNotFoundError(f"PDF '{document_id}' not found in authorized scope.")

    def evaluate_decision(self, matter_id: str, document_id: str, version_id: Optional[str] = None) -> Dict[str, Any]:
        """Optional Jev / local decision-intelligence triage for an authorized document."""
        detail = self.get_document_detail(matter_id, document_id, version_id)
        if detail.get("status") != "connected" or not detail.get("document"):
            return {"status": "unavailable", "reason": "Document not found or unavailable.", "jev_status": self.jev.status()}
        doc = detail["document"]
        safe_meta = {
            "document_id": doc.get("document_id"),
            "version_id": doc.get("version_id"),
            "filename": doc.get("filename"),
            "doc_type": doc.get("doc_type"),
            "language": doc.get("language"),
            "native_quality": doc.get("native_quality"),
            "review_required": bool(doc.get("page_2_review_status") == "Review required"),
        }
        result = evaluate_document_decision(safe_meta, self.jev)
        self._record_audit(normalize_matter(matter_id), "decision_triage", document_id, f"mode={result['mode']} status={result['ensemble']['status']}")
        return result

    def explain_research_with_groq(self, matter_id: str, query: str) -> Dict[str, Any]:
        """Optional evidence-constrained explanation via Groq (never replaces retrieval)."""
        matter = normalize_matter(matter_id)
        st = self.groq.status()
        if not st["configured"]:
            return {
                "status": "unavailable",
                "groq_status": st,
                "explanation": None,
                "reason": "Paste GROQ_API_KEY into .env to activate optional Groq explanations (auto-reloads with no restart).",
            }
        research = self.run_research(matter, query)
        passages = list(research.get("supporting_evidence", [])) + list(research.get("opposing_or_limiting_evidence", []))
        out = self.groq.explain_evidence(query, passages, MATTER_LABELS[matter])
        self._record_audit(matter, "groq_explain", (query or "")[:60], f"status={out['status']}")
        return out

    # ------------------------------------------------------------------
    # 3. Legal Research (Real BM25 + Exported Q01-Q10 + Graph BFS)
    # ------------------------------------------------------------------
    def _filter_passage_ok(self, passage: Dict[str, Any], court: str, date_filter: str, doc_type: str) -> bool:
        if court and not _text_matches(passage.get("court"), court):
            return False
        if doc_type and not _text_matches(passage.get("document_type") or passage.get("doc_type"), doc_type):
            return False
        if date_filter and not _text_matches(passage.get("decision_date") or passage.get("date"), date_filter):
            return False
        return True

    def _run_handoff_research(
        self,
        matter: str,
        clean_query: str,
        method: str,
        active_reranker: str,
        court: str,
        date_filter: str,
        doc_type: str,
        include_graph: bool,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        q_lower = clean_query.lower()

        # 1. Exact Q10 (Client A ONLY — never leak Q10 into Client B or Public!)
        if q_lower in ("q10", "q10 (petition-derived)") or (
            self.bundle.matter_a_research_q10
            and len(q_lower) >= 12
            and q_lower in str(self.bundle.matter_a_research_q10.get("question") or "").lower()
        ):
            if matter != "client_a":
                self._record_audit(matter, "access_denied", "Q10", "Client A petition-derived Q10 restricted")
                return {
                    "matter_id": matter,
                    "status": "restricted_scope",
                    "abstained": True,
                    "query": clean_query,
                    "method": method,
                    "reranker_config": active_reranker,
                    "reranker_confirmed_by_artifact": True,
                    "response_summary": "Abstained — Q10 is derived from Client A's private petition and is strictly restricted to Client A scope.",
                    "supporting_evidence": [],
                    "opposing_or_limiting_evidence": [],
                    "missing_information": ["Switch Active Matter to Client A to view Q10."],
                    "limitations": ["Matter-level isolation enforced on backend."],
                    "graph": {"requested": include_graph, "status": "restricted", "message": "No source-backed relationship was verified for this query.", "edges": []},
                    "diagnostics": {"scope_guard": "Blocked cross-matter Q10 access", "cache_hit": False},
                }
            q10 = self.bundle.matter_a_research_q10 or {}
            supporting = [
                {
                    "title": f"{item.get('document_id') or 'Passage'} ({item.get('version_id') or 'v1'})",
                    "source_id": item.get("evidence_id") or item.get("source_id") or "",
                    "matter_id": _canonical_matter(str(item.get("matter_id") or "public")),
                    "document_id": item.get("document_id"),
                    "version_id": item.get("version_id") or "v1",
                    "locator": item.get("passage_id") or item.get("page") or "passage",
                    "passage": item.get("text_preview") or item.get("exact_text") or "",
                    "rank": item.get("rank") or idx + 1,
                    "score_label": f"Reranker ({active_reranker})",
                    "score": round(float(item.get("reranker_score", 0.0)), 4) if item.get("reranker_score") is not None else None,
                }
                for idx, item in enumerate(q10.get("supporting_evidence_candidates", []) or q10.get("ranked_evidence", [])[:8])
            ]
            opposing = [
                {
                    "title": f"{item.get('document_id') or 'Limiting Passage'}",
                    "source_id": item.get("evidence_id") or item.get("source_id") or "",
                    "matter_id": _canonical_matter(str(item.get("matter_id") or "public")),
                    "document_id": item.get("document_id"),
                    "version_id": item.get("version_id") or "v1",
                    "locator": item.get("passage_id") or "passage",
                    "passage": item.get("text_preview") or item.get("exact_text") or "",
                    "rank": item.get("rank") or idx + 1,
                    "score_label": "Potentially contrary / limiting",
                    "score": round(float(item.get("reranker_score", 0.0)), 4) if item.get("reranker_score") is not None else None,
                }
                for idx, item in enumerate(q10.get("potentially_contrary_or_limiting_evidence", []))
            ]
            doc_ids = list({str(x.get("document_id") or "") for x in supporting if x.get("document_id")})
            g_edges = self.bundle.graph.edges_for_documents(doc_ids) if (include_graph and self.bundle.graph) else []
            self._record_audit(matter, "research_query", "Q10", f"supporting={len(supporting)} opposing={len(opposing)}")
            return {
                "matter_id": matter,
                "status": "connected",
                "abstained": bool(q10.get("abstain", False)),
                "query": q10.get("question") or clean_query,
                "method": "hybrid_rrf_rerank (exported Q10)",
                "reranker_config": active_reranker,
                "reranker_confirmed_by_artifact": True,
                "response_summary": q10.get("answer") or "Exported evidence-grounded Q10 synthesis loaded from Task 10 output.",
                "supporting_evidence": supporting,
                "opposing_or_limiting_evidence": opposing,
                "missing_information": list(q10.get("missing_evidence", [])),
                "limitations": list(q10.get("limitations", [])) + [
                    "Served from verified exported Task 10 A_all_negatives reranked output (live neural re-encoding requires torch/transformers/safetensors)."
                ],
                "graph": {
                    "requested": include_graph,
                    "status": "verified" if g_edges else "no_verified_path",
                    "message": (
                        f"{len(g_edges)} source-backed graph relationship(s) verified."
                        if g_edges
                        else "No source-backed relationship was verified for this query."
                    ),
                    "edges": g_edges,
                },
                "diagnostics": {
                    "pipeline": str(q10.get("pipeline", {}).get("public_retrieval", "BM25 + E5 + RRF")),
                    "reranker": active_reranker,
                    "candidate_count": q10.get("pipeline", {}).get("candidate_count", 40),
                    "private_candidates": q10.get("pipeline", {}).get("private_retrieval", {}).get("private_candidate_count", 0),
                    "cross_matter_sources_loaded": 0,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "source": "matters/matter-a/data/research_Q10.json",
                    "cache_hit": False,
                },
            }

        # 2. Match exported public queries Q01-Q09 (sparse / dense / hybrid)
        matched_pq = None
        for pq in self.bundle.public_queries:
            qid = str(pq.get("query_id") or "").lower()
            qtxt = str(pq.get("question") or "").lower()
            if q_lower == qid or (len(q_lower) >= 12 and q_lower in qtxt):
                matched_pq = pq
                break
        if matched_pq is not None:
            method_map = {"bm25": "sparse", "sparse": "sparse", "dense": "dense", "hybrid_rrf_rerank": "hybrid", "hybrid": "hybrid"}
            want_method = method_map.get(method.lower(), "hybrid")
            row = next(
                (r for r in self.bundle.public_query_results if r.get("query_id") == matched_pq["query_id"] and r.get("method") == want_method),
                None,
            )
            hits = (row or {}).get("hits", [])
            supporting = []
            for idx, h in enumerate(hits):
                pid = str(h.get("passage_id") or "")
                p_meta = self.bundle.passages_by_id.get(pid, {})
                if not self._filter_passage_ok(p_meta, court, date_filter, doc_type):
                    continue
                reg = self.bundle.public_registry_by_id.get(str(h.get("evidence_id") or "")) or {}
                supporting.append(
                    {
                        "title": p_meta.get("title") or h.get("document_id") or pid,
                        "source_id": h.get("evidence_id") or reg.get("evidence_id") or reg.get("source_id") or pid,
                        "matter_id": "public",
                        "document_id": h.get("document_id") or p_meta.get("document_id"),
                        "version_id": "v1",
                        "locator": pid,
                        "passage": reg.get("exact_text") or p_meta.get("text") or h.get("text_preview") or "",
                        "rank": h.get("rank") or idx + 1,
                        "score_label": f"Exported {want_method} ({active_reranker if want_method=='hybrid' else want_method})",
                        "score": round(float(h.get("score", 0.0)), 4) if h.get("score") is not None else None,
                    }
                )
            doc_ids = list({str(s.get("document_id") or "") for s in supporting if s.get("document_id")})
            g_edges = self.bundle.graph.edges_for_documents(doc_ids) if (include_graph and self.bundle.graph) else []
            gpa = self.bundle.graph_path_audit or {}
            verified_path = (
                gpa.get("verified_path")
                if (include_graph and gpa.get("query_seeded_path_found") and str(gpa.get("query_id") or "").upper() == str(matched_pq["query_id"]).upper())
                else None
            )
            path_edges = gpa.get("edge_evidence", []) if verified_path else []
            graph_status = "verified_query_seeded_path" if verified_path else ("verified" if g_edges else "no_verified_path")
            graph_msg = (
                f"Verified 2-hop query-seeded path for {matched_pq['query_id']}: {' → '.join(verified_path)} ({len(path_edges)} evidence-backed edges)."
                if verified_path
                else (
                    f"{len(g_edges)} source-backed graph relationship(s) verified."
                    if g_edges
                    else "No source-backed relationship was verified for this query."
                )
            )
            summary = (
                f"Loaded {len(supporting)} verified passage(s) for {matched_pq['query_id']} using exported '{want_method}' retrieval results. "
                "Retrieved text is evidence for review, not legal advice."
                if supporting
                else f"Abstained — no {matched_pq['query_id']} passages matched the active court/date/document-type filters."
            )
            self._record_audit(matter, "research_query", matched_pq["query_id"], f"method={want_method} hits={len(supporting)}")
            return {
                "matter_id": matter,
                "status": "connected" if supporting else "insufficient_evidence",
                "abstained": not bool(supporting),
                "query": matched_pq.get("question") or clean_query,
                "method": want_method,
                "reranker_config": active_reranker,
                "reranker_confirmed_by_artifact": True,
                "response_summary": summary,
                "supporting_evidence": supporting[:10],
                "opposing_or_limiting_evidence": [],
                "missing_information": [] if supporting else ["No passages matched the active filters."],
                "limitations": [
                    "Dense E5 / cross-encoder live re-scoring requires optional torch/transformers packages; exported Q01–Q09 rankings are genuine handoff outputs."
                ],
                "graph": {
                    "requested": include_graph,
                    "status": graph_status,
                    "message": graph_msg,
                    "verified_path": verified_path,
                    "path_edge_evidence": path_edges,
                    "edges": g_edges,
                },
                "diagnostics": {
                    "bm25": "Loaded (9,401 passages)" if self.bundle.bm25 else "Unavailable",
                    "dense": "Exported rankings loaded; live encoding requires torch/transformers",
                    "reranker": active_reranker,
                    "graph_nodes_edges": f"{len(self.bundle.graph.nodes)} / {len(self.bundle.graph.edges)}" if self.bundle.graph else "Unavailable",
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "cache_hit": False,
                },
            }

        # 3. Free-form query -> REAL pure-Python Okapi BM25 ranking over all 9,401 passages!
        if not clean_query:
            return {
                "matter_id": matter,
                "status": "insufficient_evidence",
                "abstained": True,
                "query": "",
                "method": "bm25",
                "reranker_config": active_reranker,
                "reranker_confirmed_by_artifact": True,
                "response_summary": "Enter a legal question or click an example query (Q01, Q04, Q09, Q10).",
                "supporting_evidence": [],
                "opposing_or_limiting_evidence": [],
                "missing_information": [],
                "limitations": [],
                "graph": {"requested": include_graph, "status": "no_verified_path", "message": "No source-backed relationship was verified for this query.", "edges": []},
                "diagnostics": {"bm25": "Idle", "cache_hit": False},
            }

        bm25_hits = self.bundle.bm25.search(clean_query, top_k=60) if self.bundle.bm25 else []
        supporting = []
        excluded_filter = 0
        for pid, score in bm25_hits:
            p_meta = self.bundle.passages_by_id.get(pid, {})
            if not self._filter_passage_ok(p_meta, court, date_filter, doc_type):
                excluded_filter += 1
                continue
            doc_id = str(p_meta.get("document_id") or "")
            # Resolve matching evidence_id inside public registry for click-to-open citation
            text_val = str(p_meta.get("text") or "")
            supporting.append(
                {
                    "title": f"{p_meta.get('title') or doc_id}",
                    "source_id": pid,
                    "matter_id": "public",
                    "document_id": doc_id,
                    "version_id": "v1",
                    "locator": f"{pid} ({p_meta.get('court') or 'court not stated'})",
                    "passage": text_val[:520] + ("…" if len(text_val) > 520 else ""),
                    "rank": len(supporting) + 1,
                    "score_label": "Okapi BM25 (live, 9,401 passages)",
                    "score": score,
                }
            )
            if len(supporting) >= 10:
                break

        doc_ids = list({str(s.get("document_id") or "") for s in supporting if s.get("document_id")})
        g_edges = self.bundle.graph.edges_for_documents(doc_ids) if (include_graph and self.bundle.graph) else []
        dense_note = (
            "Live neural dense/reranker packages not installed; executed real pure-Python Okapi BM25 over all 9,401 indexed passages."
            if not self.bundle.ml_runtime["neural_inference_ready"]
            else "Executed live BM25 ranking."
        )
        self._record_audit(matter, "research_query", clean_query[:60], f"bm25_hits={len(supporting)}")
        return {
            "matter_id": matter,
            "status": "connected" if supporting else "insufficient_evidence",
            "abstained": not bool(supporting),
            "query": clean_query,
            "method": "bm25_live" if method in ("bm25", "sparse") else f"{method} (BM25 live fallback)",
            "reranker_config": active_reranker,
            "reranker_confirmed_by_artifact": True,
            "response_summary": (
                f"Ranked {len(supporting)} public corpus passage(s) via live Okapi BM25 across {len(self.bundle.passages_by_id):,} indexed passages. "
                "Retrieved text is presented for review, not as a definitive legal holding."
                if supporting
                else "Abstained — no indexed passages matched the query and active filters."
            ),
            "supporting_evidence": supporting,
            "opposing_or_limiting_evidence": [],
            "missing_information": [] if supporting else ["Try broadening the question or clearing court/date/document filters."],
            "limitations": [dense_note],
            "graph": {
                "requested": include_graph,
                "status": "verified" if g_edges else "no_verified_path",
                "message": (
                    f"{len(g_edges)} source-backed graph relationship(s) verified."
                    if g_edges
                    else "No source-backed relationship was verified for this query."
                ),
                "edges": g_edges,
            },
            "diagnostics": {
                "bm25": f"LIVE Okapi BM25 ({len(self.bundle.passages_by_id):,} passages, index load {self.bundle.bm25.load_ms if self.bundle.bm25 else 0} ms)",
                "excluded_by_filters": excluded_filter,
                "dense": "Requires torch/transformers/safetensors/numpy for ad-hoc query encoding",
                "reranker": f"{active_reranker} (checkpoint present on disk; live inference requires ML stack)",
                "graph_expansion": f"{len(g_edges)} verified edges" if include_graph else "Disabled",
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "cache_hit": False,
            },
        }

    def run_research(
        self,
        matter_id: str,
        query: str,
        method: str = "hybrid_rrf_rerank",
        reranker: str = "",
        court: str = "",
        date_filter: str = "",
        doc_type: str = "",
        include_graph: bool = False,
    ) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        clean_query = (query or "").strip()
        active_reranker = reranker.strip() or self._default_reranker_label()

        if self.bundle.is_handoff:
            cache_digest = hashlib.sha256(
                json.dumps({"q": clean_query, "m": method, "r": active_reranker, "c": court, "d": date_filter, "t": doc_type, "g": include_graph}, sort_keys=True).encode("utf-8")
            ).hexdigest()[:16]
            key = MatterCacheKey(matter_id=matter, operation="research", index_id="VAIDH_APP_DATA", model_id=active_reranker, query_digest=cache_digest)
            cached = self.cache.get(key)
            if cached is not None:
                res = dict(cached)
                diag = dict(res.get("diagnostics", {}))
                diag["cache_hit"] = True
                res["diagnostics"] = diag
                return res
            res = self._run_handoff_research(matter, clean_query, method, active_reranker, court, date_filter, doc_type, include_graph)
            self.cache.set(key, res)
            return res

        # Generic ArtifactStore fallback (used by missing-artifact & temp-fixture tests)
        idx_status = self.store.get_status_map()["retrieval_indexes"]
        out_status = self.store.get_status_map()["research_outputs"]
        if idx_status.status != "connected" and out_status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "abstained": True,
                "query": clean_query,
                "method": method,
                "reranker_config": active_reranker,
                "reranker_confirmed_by_artifact": False,
                "response_summary": "Abstained — retrieval indexes and research output artifacts are not connected. VAIDH does not fabricate legal holdings, passages, or citations.",
                "supporting_evidence": [],
                "opposing_or_limiting_evidence": [],
                "missing_information": ["BM25 and dense retrieval index artifacts not connected."],
                "limitations": ["Evidence-first abstention enforced whenever backing artifacts are unavailable."],
                "graph": {"requested": include_graph, "status": "unavailable", "message": "No source-backed relationship was verified for this query.", "edges": []},
                "diagnostics": {"bm25": "Not loaded", "dense": "Not loaded", "reranker": active_reranker, "cache_hit": False},
            }

        raw_outputs = _extract_list(self.store.data.get("research_outputs"), "results", "queries", "records", "items")
        matched_entry = None
        if clean_query:
            ql = clean_query.lower()
            for item in raw_outputs:
                qid = str(item.get("query_id") or "").strip().lower()
                qt = str(item.get("query") or "").strip().lower()
                if ((qid and qid == ql) or (qt and qt == ql) or (len(ql) >= 4 and ql in qt)) and is_record_allowed(matter, item):
                    matched_entry = item
                    break
        if matched_entry is None:
            return {
                "matter_id": matter,
                "status": "insufficient_evidence",
                "abstained": True,
                "query": clean_query,
                "method": method,
                "reranker_config": active_reranker,
                "reranker_confirmed_by_artifact": idx_status.status == "connected",
                "response_summary": "Abstained — insufficient authorized evidence matched this query.",
                "supporting_evidence": [],
                "opposing_or_limiting_evidence": [],
                "missing_information": ["No matching authorized passages found in connected artifacts."],
                "limitations": [],
                "graph": {"requested": include_graph, "status": "no_verified_path", "message": "No source-backed relationship was verified for this query.", "edges": []},
                "diagnostics": {"bm25": "Unavailable", "cache_hit": False},
            }

        def _facet(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            return [
                x for x in filter_authorized_records(matter, items)
                if (not court or _text_matches(x.get("court"), court))
                and (not doc_type or _text_matches(x.get("doc_type") or x.get("type"), doc_type))
                and (not date_filter or _text_matches(x.get("date"), date_filter))
            ]

        supporting = _facet(matched_entry.get("supporting_evidence", []))
        opposing = _facet(matched_entry.get("opposing_or_limiting_evidence", []))
        abstained = bool(matched_entry.get("abstained", not supporting))
        return {
            "matter_id": matter,
            "status": "connected" if supporting else "insufficient_evidence",
            "abstained": abstained,
            "query": clean_query,
            "method": method,
            "reranker_config": active_reranker,
            "reranker_confirmed_by_artifact": idx_status.status == "connected",
            "response_summary": matched_entry.get("response_summary") or "Evidence passages retrieved for review.",
            "supporting_evidence": supporting,
            "opposing_or_limiting_evidence": opposing,
            "missing_information": list(matched_entry.get("missing_information", [])),
            "limitations": list(matched_entry.get("limitations", [])),
            "graph": {"requested": include_graph, "status": "no_verified_path", "message": "No source-backed relationship was verified for this query.", "edges": []},
            "diagnostics": {"reranker": active_reranker, "cache_hit": False},
        }

    # ------------------------------------------------------------------
    # 4. Evidence Review & Claim Verification
    # ------------------------------------------------------------------
    def get_evidence_review(self, matter_id: str, selected_version: Optional[str] = None) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        effective_version = selected_version or ("v2" if matter == "client_a" else None)
        policy = {
            "expected_claim_count": 9,
            "allowed_outcomes": ["Supported", "Unsupported", "Needs Review"],
            "missing_date_rule": "Petition payment date remains null / 'Not stated'. Invoice due date 15 March 2026 is NOT a payment receipt date.",
            "uncertainty_rule": "Uncertain claims (including C07–C09) remain 'Needs Review' unless source evidence warrants reclassification.",
        }

        if self.bundle.is_handoff:
            if matter != "client_a":
                return {
                    "matter_id": matter,
                    "status": "restricted_scope",
                    "selected_version": None,
                    "available_versions": [],
                    "newer_version_notice": None,
                    "reason": f"Client A payment comparison and nine claim-verification checks are strictly isolated to Client A and excluded from '{MATTER_LABELS[matter]}'.",
                    "payment_comparison": {"available": False, "rows": [], "side_by_side": [], "version_differences": []},
                    "claims": [],
                    "claim_metrics": None,
                    "claim_policy": policy,
                }
            facts_all = self.bundle.matter_a_payment_facts or {}
            ver_key = effective_version if effective_version in facts_all else "v2"
            ver_facts = facts_all.get(ver_key, {})
            pet = ver_facts.get("petition", {})
            rep = ver_facts.get("response", {})

            def _fmt_date(val: Any) -> str:
                return str(val) if val else "Not stated"

            def _ev_id(obj: Dict[str, Any], field: str) -> str:
                return str(((obj.get("evidence") or {}).get(field) or {}).get("source_id") or "")

            def _ev_ver(obj: Dict[str, Any], field: str) -> str:
                return str(((obj.get("evidence") or {}).get(field) or {}).get("version_id") or "")

            side_by_side = [
                {
                    "field": "Payment Status (assertion)",
                    "petition_value": pet.get("payment_status") or "Not stated",
                    "reply_value": rep.get("payment_status") or "Not stated",
                    "petition_source_id": _ev_id(pet, "payment_status"),
                    "petition_version_id": _ev_ver(pet, "payment_status"),
                    "reply_source_id": _ev_id(rep, "payment_status"),
                    "reply_version_id": _ev_ver(rep, "payment_status"),
                },
                {
                    "field": "Amount Paid (INR)",
                    "petition_value": f"INR {pet['amount_paid_inr']:,}" if pet.get("amount_paid_inr") is not None else "Not stated",
                    "reply_value": f"INR {rep['amount_paid_inr']:,}" if rep.get("amount_paid_inr") is not None else "Not stated",
                    "petition_source_id": _ev_id(pet, "amount_paid_inr"),
                    "petition_version_id": _ev_ver(pet, "amount_paid_inr"),
                    "reply_source_id": _ev_id(rep, "amount_paid_inr"),
                    "reply_version_id": _ev_ver(rep, "amount_paid_inr"),
                },
                {
                    "field": "Payment Receipt Date",
                    "petition_value": _fmt_date(pet.get("payment_date")),
                    "reply_value": _fmt_date(rep.get("payment_date")),
                    "petition_source_id": _ev_id(pet, "payment_date"),
                    "petition_version_id": _ev_ver(pet, "payment_date"),
                    "reply_source_id": _ev_id(rep, "payment_date"),
                    "reply_version_id": _ev_ver(rep, "payment_date"),
                },
                {
                    "field": "Invoice Due Date (separate from receipt)",
                    "petition_value": "15 March 2026 (due date only, NOT payment date)",
                    "reply_value": "See response assertion above",
                    "petition_source_id": _ev_id(pet, "payment_date"),
                    "petition_version_id": _ev_ver(pet, "payment_date"),
                    "reply_source_id": "",
                    "reply_version_id": "",
                },
            ]

            v1_date = ((facts_all.get("v1") or {}).get("response") or {}).get("payment_date") or "Not stated"
            v2_date = ((facts_all.get("v2") or {}).get("response") or {}).get("payment_date") or "Not stated"
            v2_src = _ev_id((facts_all.get("v2") or {}).get("response") or {}, "payment_date")
            diffs = [
                {"field": "Response payment date", "v1": str(v1_date), "v2": str(v2_date), "source_id": v2_src, "version_id": "v2"}
            ]

            claims_formatted = []
            for c in self.bundle.matter_a_claims:
                ref = c.get("evidence_ref") or {}
                cid = str(c.get("claim_id") or "")
                decision_raw = str(c.get("decision") or "needs review").lower()
                reason_raw = str(c.get("reason") or "Not stated")
                source_found = bool(ref.get("source_id"))
                if decision_raw == "needs review":
                    if "source_record_not_found" in reason_raw:
                        if cid == "C07":
                            next_action = (
                                "Verify source provenance and matter permissions. "
                                "Note: C07 is designed to test cross-matter isolation, but the recorded outcome is "
                                "source_record_not_found — not a confirmed access block without explicit audit proof."
                            )
                        else:
                            next_action = (
                                "Locate or supply the missing source record before re-evaluating. "
                                "Do not assume the claim is Unsupported from a missing record alone."
                            )
                    elif source_found:
                        next_action = (
                            "Human legal reviewer must read the resolved passage in context to determine "
                            "whether it supports or contradicts the claim."
                        )
                    else:
                        next_action = "Inspect claim evidence and record permissions manually."
                elif decision_raw == "supported":
                    next_action = "Assertion matches cited source qualifiers; confirm independently before relying as fact."
                else:
                    next_action = "Verify whether an alternative or newer version record addresses the discrepancy."

                claims_formatted.append(
                    {
                        "claim_id": cid,
                        "claim": c.get("claim") or cid,
                        "outcome": decision_raw.title(),
                        "rationale": reason_raw,
                        "source_id": ref.get("source_id") or "",
                        "version_id": ref.get("version_id") or "",
                        "source_found_and_resolved": source_found,
                        "next_review_action": next_action,
                        "evidence_text": c.get("evidence_text") or "",
                        "counterfactual_of": c.get("counterfactual_of"),
                    }
                )

            return {
                "matter_id": matter,
                "status": "connected",
                "selected_version": ver_key,
                "available_versions": ["v2", "v1"],
                "newer_version_notice": (
                    "Viewing immutable historical v1 response (payment date 2026-03-28). Client A current response defaults to v2 (2026-03-30)."
                    if ver_key == "v1"
                    else None
                ),
                "current_payment_status": self.bundle.matter_a_payment_status,
                "payment_comparison": {
                    "available": True,
                    "side_by_side": side_by_side,
                    "rows": [
                        {"document_id": "matter-a-petition", "version_id": "v1", "amount": f"INR {pet['amount_paid_inr']:,}" if pet.get("amount_paid_inr") else "Not stated", "payment_date": _fmt_date(pet.get("payment_date")), "status": pet.get("payment_status") or "Not stated", "source_id": _ev_id(pet, "payment_date")},
                        {"document_id": "matter-a-response", "version_id": ver_key, "amount": f"INR {rep['amount_paid_inr']:,}" if rep.get("amount_paid_inr") else "Not stated", "payment_date": _fmt_date(rep.get("payment_date")), "status": rep.get("payment_status") or "Not stated", "source_id": _ev_id(rep, "payment_date")},
                    ],
                    "version_differences": diffs,
                    "comparison_csv": self.bundle.matter_a_payment_comparison,
                },
                "claims": claims_formatted,
                "claim_metrics": self.bundle.matter_a_claim_metrics,
                "claim_policy": policy,
            }

        # Fallback generic ArtifactStore
        status = self.store.get_status_map()["claim_verification"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "selected_version": effective_version,
                "available_versions": ["v2", "v1"] if matter == "client_a" else [],
                "newer_version_notice": ("Viewing historical v1. Client A current response defaults to v2." if (matter == "client_a" and effective_version == "v1") else None),
                "reason": "Claim verification and payment comparison artifacts are not connected. Amounts, dates, statuses, and the nine claim outcomes are never hardcoded or invented.",
                "expected_artifacts": status.expected_candidates,
                "payment_comparison": {"available": False, "petition_payment_date": "Not stated", "rows": [], "version_differences": []},
                "claims": [],
                "claim_policy": policy,
            }
        payload = self.store.data.get("claim_verification")
        raw_claims = _extract_list(payload, "claims", "checks", "records", "items")
        authorized_claims = filter_authorized_records(matter, raw_claims)
        raw_payments = _extract_list(payload, "payment_comparison", "payments")
        authorized_payments = filter_authorized_records(matter, raw_payments)
        ver_payments = [p for p in authorized_payments if not effective_version or not p.get("version_id") or str(p.get("version_id")).lower() == effective_version.lower()]
        sanitized_payments = []
        for p in ver_payments:
            row = dict(p)
            if not row.get("payment_date"):
                row["payment_date"] = "Not stated"
            sanitized_payments.append(row)
        return {
            "matter_id": matter,
            "status": "connected",
            "selected_version": effective_version,
            "available_versions": sorted({str(p.get("version_id")) for p in authorized_payments if p.get("version_id")}) or (["v2", "v1"] if matter == "client_a" else []),
            "newer_version_notice": ("Historical v1 selected. Client A current response defaults to v2; historical v1 citations remain immutable." if (matter == "client_a" and effective_version == "v1") else None),
            "payment_comparison": {"available": bool(sanitized_payments), "rows": sanitized_payments, "version_differences": filter_authorized_records(matter, payload.get("version_differences", [])) if isinstance(payload, dict) else []},
            "claims": authorized_claims,
            "claim_policy": policy,
        }

    # ------------------------------------------------------------------
    # 5. Meeting Intelligence & Minutes
    # ------------------------------------------------------------------
    def get_meetings(self, matter_id: str) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        if matter != "client_a":
            return {
                "matter_id": matter,
                "status": "restricted_scope",
                "message": f"No authorized private meeting transcript exists in '{MATTER_LABELS[matter]}' scope. Client A meeting transcripts, minutes, and action items are isolated strictly to Client A, and public_eval meeting data is never exposed as public client evidence.",
                "roles": list(MEETING_ROLES),
                "transcript_spans": [],
                "minutes": {},
                "model_evaluation": None,
            }

        if self.bundle.is_handoff:
            spans = []
            for r in self.bundle.matter_a_meeting_roles:
                spans.append(
                    {
                        "span_id": r.get("span_id") or "",
                        "turn_id": r.get("turn_id") or "",
                        "speaker": r.get("speaker") or "Speaker",
                        "text": r.get("text") or "",
                        "role": r.get("predicted_label") or r.get("label") or "OTHER",
                        "confidence": round(float(r.get("confidence", 0.0)), 3) if r.get("confidence") else None,
                        "offset_start": r.get("offset_start"),
                        "offset_end": r.get("offset_end"),
                        "meeting_date": r.get("meeting_date"),
                    }
                )
            mins_raw = (self.bundle.matter_a_minutes or {}).get("sections", {})

            def _map_sec(key: str) -> List[Dict[str, Any]]:
                out = []
                for it in mins_raw.get(key, []):
                    if not isinstance(it, dict):
                        continue
                    sup = it.get("superseding_or_cancelling_span")
                    sup_id = str(sup.get("span_id") or "") if isinstance(sup, dict) else str(sup or "")
                    out.append(
                        {
                            "text": it.get("text") or "",
                            "speaker": it.get("speaker") or "",
                            "span_id": it.get("span_id") or "",
                            "role": it.get("predicted_role") or it.get("minutes_role") or "",
                            "status_at_meeting_end": it.get("status_at_meeting_end") or "",
                            "superseding_or_cancelling_span": sup_id,
                            "owner": it.get("responsible_person") or "Not stated",
                            "deadline": it.get("deadline") or it.get("date_or_deadline_text") or "Not stated",
                            "deadline_evidence": it.get("deadline_evidence") or "",
                            "confidence": round(float(it.get("confidence", 0.0)), 3) if it.get("confidence") else None,
                        }
                    )
                return out

            return {
                "matter_id": matter,
                "status": "connected",
                "meeting_date": (self.bundle.matter_a_minutes or {}).get("meeting_date"),
                "generation_method": (self.bundle.matter_a_minutes or {}).get("generation_method"),
                "roles": list(MEETING_ROLES),
                "transcript_spans": spans,
                "minutes": {
                    "actions": _map_sec("Actions and pending work"),
                    "decisions": _map_sec("Decisions"),
                    "facts": _map_sec("Relevant statements and reported facts"),
                    "legal_authorities": _map_sec("Legal authorities mentioned"),
                    "interpretations": _map_sec("Provisional legal interpretations"),
                    "required_documents": _map_sec("Document and evidence status"),
                    "recommendations": _map_sec("Recommendations"),
                    "open_questions": _map_sec("Open questions"),
                    "risks": _map_sec("Risks"),
                    "scheduled_events": _map_sec("Scheduled events"),
                    "dates": _map_sec("Deadlines"),
                    "other": _map_sec("Other meeting statements"),
                },
                "model_evaluation": self.bundle.reports.get("meeting_classifier_report"),
            }

        status = self.store.get_status_map()["meeting_outputs"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "message": "Meeting intelligence artifact is not connected in VAIDH_ARTIFACT_ROOT. No synthetic transcript spans, predicted roles, owners, or deadlines are displayed.",
                "expected_artifacts": status.expected_candidates,
                "roles": list(MEETING_ROLES),
                "transcript_spans": [],
                "minutes": {"facts": [], "discussions": [], "decisions": [], "required_documents": [], "actions": [], "risks": [], "dates": [], "open_questions": []},
                "model_evaluation": None,
            }
        payload = self.store.data.get("meeting_outputs")
        raw_spans = _extract_list(payload, "transcript_spans", "spans", "segments", "records")
        authorized_spans = [s for s in raw_spans if record_matter_tag(s) == "client_a"]
        minutes_src = payload.get("minutes", {}) if isinstance(payload, dict) else {}
        sanitized_actions = []
        for action in minutes_src.get("actions", []) if isinstance(minutes_src, dict) else []:
            if not isinstance(action, dict) or record_matter_tag(action) != "client_a":
                continue
            item = dict(action)
            if not item.get("owner"):
                item["owner"] = "Not stated"
            if not item.get("deadline"):
                item["deadline"] = "Not stated"
            sanitized_actions.append(item)

        def _ca_only(items: Any) -> List[Dict[str, Any]]:
            return [x for x in items if isinstance(x, dict) and record_matter_tag(x) == "client_a"] if isinstance(items, list) else []

        return {
            "matter_id": matter,
            "status": "connected",
            "roles": list(MEETING_ROLES),
            "transcript_spans": authorized_spans,
            "minutes": {
                "facts": _ca_only(minutes_src.get("facts", [])),
                "discussions": _ca_only(minutes_src.get("discussions", [])),
                "decisions": _ca_only(minutes_src.get("decisions", [])),
                "required_documents": _ca_only(minutes_src.get("required_documents", [])),
                "actions": sanitized_actions,
                "risks": _ca_only(minutes_src.get("risks", [])),
                "dates": _ca_only(minutes_src.get("dates", [])),
                "open_questions": _ca_only(minutes_src.get("open_questions", [])),
            },
            "model_evaluation": payload.get("model_evaluation") if isinstance(payload, dict) else None,
        }

    # ------------------------------------------------------------------
    # 6. Evaluation & Dependability
    # ------------------------------------------------------------------
    def get_evaluation(self, matter_id: str) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        if self.bundle.is_handoff:
            r = self.bundle.reports
            return {
                "matter_id": matter,
                "status": "connected",
                "report": {
                    "release_gate": r.get("release_gate"),
                    "retrieval_summary": r.get("retrieval_summary"),
                    "reranker_public_summary": r.get("reranker_public_summary"),
                    "reranker_pair_validation": r.get("reranker_pair_validation"),
                    "graph_summary": r.get("graph_summary"),
                    "graph_path_audit": r.get("graph_path_audit"),
                    "claim_metrics": r.get("claim_metrics"),
                    "meeting_classifier_report": r.get("meeting_classifier_report"),
                    "meeting_model_comparison": r.get("meeting_model_comparison"),
                    "meeting_finetuned_per_class": r.get("meeting_finetuned_per_class"),
                    "cache_benchmark": r.get("cache_benchmark"),
                    "cache_benchmark_scope_note": "Recorded on Kaggle during Task 11 evaluation — NOT a measurement of this local stdlib web server.",
                    "ocr_cer_report": r.get("ocr_cer_report"),
                    "duplicate_report": r.get("duplicate_report"),
                    "client_isolation_report": r.get("client_isolation_report"),
                    "package_validation": r.get("package_validation"),
                    "artifact_manifest_summary": r.get("artifact_manifest_summary"),
                },
                "isolation_checks": {
                    "backend_guard_active": True,
                    "public_eval_excluded": True,
                    "cache_counts_by_matter": self.cache.stats(),
                },
            }

        status = self.store.get_status_map()["evaluation_report"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "reason": "Task 11 regression and evaluation report is not connected. Metrics are withheld rather than fabricated.",
                "expected_artifacts": status.expected_candidates,
                "retrieval_metrics": None,
                "reranker_ab": None,
                "meeting_classifier_metrics": None,
                "claim_verification_metrics": None,
                "cache_benchmark": None,
                "isolation_checks": {"backend_guard_active": True, "public_eval_excluded": True, "cache_counts_by_matter": self.cache.stats()},
                "known_limitations": ["Backend handoff package is not present in this workspace."],
            }
        payload = self.store.data.get("evaluation_report")
        return {
            "matter_id": matter,
            "status": "connected",
            "report": payload if isinstance(payload, dict) else {"raw": payload},
            "isolation_checks": {"backend_guard_active": True, "public_eval_excluded": True, "cache_counts_by_matter": self.cache.stats()},
        }

    # ------------------------------------------------------------------
    # 7. Sources & Audit Trail (Unified Matter-Scoped Resolver)
    # ------------------------------------------------------------------
    def get_sources(self, matter_id: str, query: str = "", offset: int = 0, limit: int = 25) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        safe_limit = max(1, min(limit, 100))
        safe_offset = max(0, offset)
        with self._audit_lock:
            audit_log = [e for e in self._audit_events if e["matter_id"] in ("system", matter)][-40:]
        audit_log.reverse()

        if self.bundle.is_handoff:
            pool = self._handoff_registry_for(matter)
            if query:
                ql = query.lower()
                matched = [
                    s for s in pool
                    if ql in str(s.get("evidence_id") or "").lower()
                    or ql in str(s.get("source_id") or "").lower()
                    or ql in str(s.get("document_id") or "").lower()
                    or ql in str(s.get("exact_text") or "").lower()
                ]
            else:
                matched = pool
            page = matched[safe_offset:safe_offset + safe_limit]
            return {
                "matter_id": matter,
                "status": "connected",
                "total": len(matched),
                "offset": safe_offset,
                "limit": safe_limit,
                "sources": [
                    {
                        "source_id": s.get("evidence_id") or s.get("source_id"),
                        "root_source_id": s.get("source_id"),
                        "matter_id": _canonical_matter(str(s.get("matter_id") or "public")),
                        "document_id": s.get("document_id"),
                        "version_id": s.get("version_id") or "v1",
                        "locator": f"p.{s['page']}" if s.get("page") else (s.get("transcript_locator") or f"{s.get('offset_start')}:{s.get('offset_end')}"),
                    }
                    for s in page
                ],
                "audit_log": audit_log,
            }

        status = self.store.get_status_map()["evidence_registry"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "reason": "Task 9 unified evidence registry is not connected. No fabricated source IDs, passages, or offsets are returned.",
                "expected_artifacts": status.expected_candidates,
                "total": 0,
                "offset": safe_offset,
                "limit": safe_limit,
                "sources": [],
                "audit_log": audit_log,
            }
        raw_sources = _extract_list(self.store.data.get("evidence_registry"), "records", "sources", "items")
        authorized = filter_authorized_records(matter, raw_sources)
        if query:
            authorized = [s for s in authorized if _text_matches(s.get("source_id"), query) or _text_matches(s.get("document_id"), query) or _text_matches(s.get("title"), query) or _text_matches(s.get("text") or s.get("passage"), query)]
        return {"matter_id": matter, "status": "connected", "total": len(authorized), "offset": safe_offset, "limit": safe_limit, "sources": authorized[safe_offset:safe_offset + safe_limit], "audit_log": audit_log}

    def resolve_source(self, matter_id: str, source_id: str, version_id: Optional[str] = None) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        if self.bundle.is_handoff:
            lookup_keys = [f"{source_id}@{version_id}"] if version_id else []
            lookup_keys.append(source_id)

            def _find(idx: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
                for k in lookup_keys:
                    if k in idx:
                        return idx[k]
                return None

            # Search authorized registries FIRST
            found = None
            if matter == "client_a":
                found = _find(self.bundle.matter_a_registry_by_id) or _find(self.bundle.public_registry_by_id)
            elif matter == "client_b":
                found = _find(self.bundle.matter_b_registry_by_id) or _find(self.bundle.public_registry_by_id)
            else:
                found = _find(self.bundle.public_registry_by_id)

            # Fallback: passage_id lookup (e.g., from live BM25 hits)
            if found is None and source_id in self.bundle.passages_by_id:
                p = self.bundle.passages_by_id[source_id]
                self._record_audit(matter, "resolve_source", source_id, "passage_index")
                return {
                    "matter_id": matter,
                    "status": "connected",
                    "source": {
                        "source_id": source_id,
                        "matter_id": "public",
                        "document_id": p.get("document_id"),
                        "version_id": "v1",
                        "locator": f"{source_id} ({p.get('court') or 'court not stated'})",
                        "offsets": {"start": p.get("start_char"), "end": p.get("end_char")},
                        "text": p.get("text") or "",
                        "sha256": p.get("document_text_sha256"),
                    },
                }

            if found is not None:
                res = {
                    "source_id": found.get("evidence_id") or found.get("source_id"),
                    "root_source_id": found.get("source_id"),
                    "matter_id": _canonical_matter(str(found.get("matter_id") or "public")),
                    "document_id": found.get("document_id"),
                    "version_id": found.get("version_id") or "v1",
                    "locator": f"p.{found['page']}" if found.get("page") else (found.get("transcript_locator") or "offset span"),
                    "offsets": {"start": found.get("offset_start"), "end": found.get("offset_end"), "unit": found.get("offset_unit")},
                    "text": found.get("exact_text") or "",
                    "sha256": found.get("text_sha256"),
                    "visibility": found.get("visibility"),
                }
                if res["matter_id"] == "client_a" and str(res["version_id"]).lower() in ("v1", "1", "1.0"):
                    res["newer_version_notice"] = "Historical immutable v1 citation. Client A current response defaults to v2."
                self._record_audit(matter, "resolve_source", source_id, f"version={res['version_id']}")
                return {"matter_id": matter, "status": "connected", "source": res}

            # Check other private matter ONLY to raise strict 403 + audit
            other_idx = self.bundle.matter_b_registry_by_id if matter == "client_a" else (self.bundle.matter_a_registry_by_id if matter == "client_b" else None)
            checks = [other_idx] if other_idx is not None else [self.bundle.matter_a_registry_by_id, self.bundle.matter_b_registry_by_id]
            for chk in checks:
                if _find(chk) is not None:
                    self._record_audit(matter, "access_denied", source_id, "Cross-matter source resolution blocked")
                    raise MatterAccessError(f"Access denied: source '{source_id}' belongs to another matter and cannot be accessed under '{matter}'.")
            return {"matter_id": matter, "status": "not_found", "source_id": source_id, "source": None}

        status = self.store.get_status_map()["evidence_registry"]
        if status.status != "connected":
            return {"matter_id": matter, "status": "unavailable", "source_id": source_id, "reason": "Evidence registry artifact is not connected."}
        raw_sources = _extract_list(self.store.data.get("evidence_registry"), "records", "sources", "items")
        matches = [s for s in raw_sources if str(s.get("source_id") or s.get("id") or "") == source_id]
        target = _select_preferred_version(matches, matter, version_id)
        if target is None:
            return {"matter_id": matter, "status": "not_found", "source_id": source_id, "source": None}
        try:
            assert_record_allowed(matter, target, resource_label=f"source '{source_id}'")
        except MatterAccessError:
            self._record_audit(matter, "access_denied", source_id, "Cross-matter source resolution blocked")
            raise
        result = dict(target)
        owner = record_matter_tag(target)
        ver = str(target.get("version_id") or target.get("version") or "").lower()
        if owner == "client_a" and ver in ("v1", "1", "1.0"):
            result["newer_version_notice"] = "Historical immutable v1 citation. Client A current response defaults to v2."
        self._record_audit(matter, "resolve_source", source_id, f"version={ver or 'unspecified'}")
        return {"matter_id": matter, "status": "connected", "source": result}

    def export_scoped_audit(self, matter_id: str) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        if self.bundle.is_handoff:
            pool = self._handoff_registry_for(matter)
            # Export matter-private rows + metadata summary of public corpus (capped cleanly with honest flag)
            max_export = 250
            exported = pool[:max_export]
            with self._audit_lock:
                audit_log = [e for e in self._audit_events if e["matter_id"] in ("system", matter)][-200:]
            audit_log.reverse()
            self._record_audit(matter, "export_audit", matter, f"sources_total={len(pool)} exported={len(exported)}")
            return {
                "exported_at": _utc_now_iso(),
                "matter_id": matter,
                "matter_label": MATTER_LABELS[matter],
                "scope_enforced": True,
                "public_eval_excluded": True,
                "artifact_mode": "live_handoff_bundle",
                "documents_count": len(self._build_handoff_doc_rows(matter)),
                "sources_count": len(pool),
                "exported_sources_count": len(exported),
                "truncated": len(pool) > max_export,
                "sources": [
                    {
                        "source_id": s.get("evidence_id") or s.get("source_id"),
                        "matter_id": _canonical_matter(str(s.get("matter_id") or "public")),
                        "document_id": s.get("document_id"),
                        "version_id": s.get("version_id") or "v1",
                    }
                    for s in exported
                ],
                "audit_log": audit_log,
            }

        status = self.store.get_status_map()["evidence_registry"]
        raw_sources = _extract_list(self.store.data.get("evidence_registry"), "records", "sources", "items") if status.status == "connected" else []
        authorized_sources = filter_authorized_records(matter, raw_sources)
        docs = self.get_documents(matter)
        with self._audit_lock:
            audit_log = [e for e in self._audit_events if e["matter_id"] in ("system", matter)][-200:]
        audit_log.reverse()
        self._record_audit(matter, "export_audit", matter, f"sources={len(authorized_sources)}")
        return {
            "exported_at": _utc_now_iso(),
            "matter_id": matter,
            "matter_label": MATTER_LABELS[matter],
            "scope_enforced": True,
            "public_eval_excluded": True,
            "artifact_mode": self.store.summary()["mode"],
            "documents_count": len(docs["documents"]),
            "sources_count": len(authorized_sources),
            "exported_sources_count": len(authorized_sources),
            "truncated": False,
            "sources": authorized_sources,
            "audit_log": audit_log,
        }
