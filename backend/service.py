"""VAIDH backend service layer.

Connects to validated artifacts when present, enforces matter-level access
control on every operation, maintains matter-aware caching, and returns honest
unavailable states when backend handoff artifacts are absent.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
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


MEETING_ROLES: Tuple[str, ...] = (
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
    "OTHER",
)

ASSET_MAP: List[Dict[str, str]] = [
    {
        "filename": "01_welcome_courthouse.jpg",
        "section": "Welcome Page Hero",
        "role": "Primary hero atmospheric background with dark midnight navy overlay",
    },
    {
        "filename": "08_workspace_architecture_columns.jpg",
        "section": "Workspace Overview",
        "role": "Subtle architectural editorial accent beside section header",
    },
    {
        "filename": "02_documents_law_library.jpg",
        "section": "Document Intelligence",
        "role": "Compact law library editorial visual",
    },
    {
        "filename": "03_legal_research_evidence_desk.jpg",
        "section": "Legal Research",
        "role": "Compact legal evidence desk visual",
    },
    {
        "filename": "05_claim_verification_justice_scales.jpg",
        "section": "Evidence Review & Claim Verification",
        "role": "Compact justice scales editorial visual",
    },
    {
        "filename": "07_meeting_intelligence_boardroom.jpg",
        "section": "Meeting Intelligence & Minutes",
        "role": "Compact boardroom editorial visual",
    },
    {
        "filename": "04_courtroom_workspace.jpg",
        "section": "Evaluation & Dependability",
        "role": "Subtle atmospheric courtroom divider above section header",
    },
    {
        "filename": "06_legal_reference_open_books.jpg",
        "section": "Sources & Audit Trail",
        "role": "Compact open law books visual and empty-state accent",
    },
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


class VaidhService:
    """Thread-safe backend façade for the VAIDH two-page application."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.store: ArtifactStore = load_artifacts(config)
        self.cache = ScopedCache()
        self._audit_lock = threading.Lock()
        self._audit_events: List[Dict[str, Any]] = []
        self._record_audit("system", "startup", "system", f"Mode: {self.store.summary()['mode']}")

    def reload_artifacts(self) -> Dict[str, Any]:
        self.store = load_artifacts(self.config)
        self.cache.clear_all()
        self._record_audit("system", "reload_artifacts", "system", f"Connected: {self.store.connected_count()}")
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
            if len(self._audit_events) > 200:
                self._audit_events = self._audit_events[-200:]

    def _hindi_page2_accepted(self) -> bool:
        payload = self.store.data.get("ocr_validation")
        if not isinstance(payload, dict):
            return False
        status = str(payload.get("hindi_contract_act_page_2_status") or payload.get("status") or "").lower()
        return status in ("accepted", "verified", "approved")

    def _default_reranker_label(self) -> str:
        manifest = self.store.data.get("retrieval_indexes")
        if isinstance(manifest, dict):
            selected = manifest.get("selected_reranker") or manifest.get("default_reranker")
            if isinstance(selected, str) and selected.strip():
                return selected.strip()
        return self.config.default_reranker_config

    def _apply_doc_policy_flags(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        enriched = dict(doc)
        filename = str(enriched.get("filename") or enriched.get("title") or "").lower()
        if "hindi" in filename and "contract" in filename and not self._hindi_page2_accepted():
            enriched["page_2_review_status"] = "Review required"
            enriched["review_notice"] = (
                "Hindi Contract Act page 2 remains 'Review required' until an accepted "
                "OCR/visual validation artifact is provided."
            )
        version = str(enriched.get("version_id") or enriched.get("version") or "").lower()
        if record_matter_tag(enriched) == "client_a" and version in ("v1", "1", "1.0"):
            enriched["newer_version_notice"] = (
                "Historical v1 citation. Client A current response defaults to v2; "
                "v1 remains immutable and resolvable."
            )
        return enriched

    # ------------------------------------------------------------------
    # System / Metadata
    # ------------------------------------------------------------------
    def get_system_status(self) -> Dict[str, Any]:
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
            "matters": [
                {
                    "id": m,
                    "label": MATTER_LABELS[m],
                    "description": MATTER_DESCRIPTIONS[m],
                }
                for m in VALID_MATTERS
            ],
            "default_matter": self.config.default_matter,
            "default_reranker": self._default_reranker_label(),
            "reranker_confirmed_by_artifact": isinstance(self.store.data.get("retrieval_indexes"), dict),
            "hindi_contract_act_page_2_accepted": self._hindi_page2_accepted(),
            "assets": ASSET_MAP,
            "artifact_status": self.store.summary(),
            "cache_counts_by_matter": self.cache.stats(),
        }

    # ------------------------------------------------------------------
    # 1. Workspace Overview
    # ------------------------------------------------------------------
    def get_overview(self, matter_id: str) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        raw_docs = _extract_list(self.store.data.get("documents"), "documents", "records", "items")
        raw_sources = _extract_list(self.store.data.get("evidence_registry"), "records", "sources", "items")

        public_docs = [d for d in raw_docs if record_matter_tag(d) in ("public", "shared")]
        private_docs = [d for d in raw_docs if record_matter_tag(d) == matter and matter != "public"]
        authorized_sources = filter_authorized_records(matter, raw_sources)
        public_sources = [s for s in raw_sources if record_matter_tag(s) in ("public", "shared")]
        private_sources = [s for s in raw_sources if record_matter_tag(s) == matter and matter != "public"]

        docs_connected = self.store.get_status_map()["documents"].status == "connected"
        sources_connected = self.store.get_status_map()["evidence_registry"].status == "connected"

        manual_notices: List[Dict[str, str]] = []
        if not self._hindi_page2_accepted():
            manual_notices.append(
                {
                    "severity": "review",
                    "title": "Hindi Contract Act — Page 2 OCR Review Required",
                    "detail": (
                        "No accepted OCR/visual validation artifact is present. "
                        "Page 2 remains marked 'Review required'."
                    ),
                }
            )
        if not docs_connected or not sources_connected:
            manual_notices.append(
                {
                    "severity": "pending",
                    "title": "Backend Handoff Artifacts Pending",
                    "detail": (
                        "Document corpora, Task 9 evidence registry, Task 10 outputs, and Task 11 "
                        "regression report were not found in the workspace. Counts remain unset "
                        "rather than fabricated."
                    ),
                }
            )
        if matter == "client_a":
            manual_notices.append(
                {
                    "severity": "info",
                    "title": "Client A Version Policy Active",
                    "detail": (
                        "When response artifacts are connected, Client A defaults to v2 "
                        "while preserving immutable historical v1 citations with a newer-version notice."
                    ),
                }
            )

        self._record_audit(matter, "view_overview", matter, "Loaded workspace overview")

        with self._audit_lock:
            scoped_activity = [
                e for e in self._audit_events
                if e["matter_id"] in ("system", matter)
            ][-10:]
        scoped_activity.reverse()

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
                "available": (docs_connected or sources_connected),
                "is_public_only": matter == "public",
                "private_document_count": (
                    len(private_docs) if (docs_connected and matter != "public") else None
                ),
                "private_source_count": (
                    len(private_sources) if (sources_connected and matter != "public") else None
                ),
                "authorized_source_count": len(authorized_sources) if sources_connected else None,
            },
            "version_policy": {
                "default_version": "v2" if matter == "client_a" else None,
                "historical_preserved": True,
                "public_eval_excluded_from_public_evidence": True,
            },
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
    ) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["documents"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "reason": (
                    "Document corpus artifact is not connected in VAIDH_ARTIFACT_ROOT. "
                    "No placeholder or fabricated documents are displayed."
                ),
                "expected_artifacts": status.expected_candidates,
                "documents": [],
                "facets": {"types": [], "languages": [], "versions": []},
                "hindi_contract_act_page_2_status": (
                    "Accepted" if self._hindi_page2_accepted() else "Review required"
                ),
            }

        raw_docs = _extract_list(self.store.data.get("documents"), "documents", "records", "items")
        authorized = filter_authorized_records(matter, raw_docs)

        all_types = sorted({str(d.get("doc_type") or d.get("type") or "") for d in authorized if d.get("doc_type") or d.get("type")})
        all_langs = sorted({str(d.get("language") or "") for d in authorized if d.get("language")})
        all_vers = sorted({str(d.get("version_id") or d.get("version") or "") for d in authorized if d.get("version_id") or d.get("version")})

        filtered: List[Dict[str, Any]] = []
        for doc in authorized:
            d_type = str(doc.get("doc_type") or doc.get("type") or "")
            d_lang = str(doc.get("language") or "")
            d_ver = str(doc.get("version_id") or doc.get("version") or "")
            if doc_type and d_type.lower() != doc_type.lower():
                continue
            if language and d_lang.lower() != language.lower():
                continue
            if version and d_ver.lower() != version.lower():
                continue
            if query and not (
                _text_matches(doc.get("filename"), query)
                or _text_matches(doc.get("title"), query)
                or _text_matches(doc.get("document_id"), query)
            ):
                continue
            filtered.append(self._apply_doc_policy_flags(doc))

        return {
            "matter_id": matter,
            "status": "connected",
            "documents": filtered,
            "total_authorized": len(authorized),
            "facets": {
                "types": all_types,
                "languages": all_langs,
                "versions": all_vers,
            },
            "hindi_contract_act_page_2_status": (
                "Accepted" if self._hindi_page2_accepted() else "Review required"
            ),
        }

    def get_document_detail(
        self,
        matter_id: str,
        document_id: str,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["documents"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "reason": "Document corpus artifact is not connected.",
            }

        raw_docs = _extract_list(self.store.data.get("documents"), "documents", "records", "items")
        matches = [
            d for d in raw_docs
            if str(d.get("document_id") or d.get("id") or "") == document_id
        ]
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
        return {
            "matter_id": matter,
            "status": "connected",
            "document": self._apply_doc_policy_flags(target),
        }

    # ------------------------------------------------------------------
    # 3. Legal Research
    # ------------------------------------------------------------------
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
        idx_status = self.store.get_status_map()["retrieval_indexes"]
        out_status = self.store.get_status_map()["research_outputs"]

        cache_digest = hashlib.sha256(
            json.dumps(
                {
                    "q": clean_query,
                    "method": method,
                    "reranker": active_reranker,
                    "court": court,
                    "date": date_filter,
                    "doc_type": doc_type,
                    "graph": include_graph,
                },
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()[:16]

        cache_key = MatterCacheKey(
            matter_id=matter,
            operation="research",
            index_id=idx_status.relative_path or "unconnected",
            model_id=active_reranker,
            query_digest=cache_digest,
        )

        if idx_status.status != "connected" and out_status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "abstained": True,
                "query": clean_query,
                "method": method,
                "reranker_config": active_reranker,
                "reranker_confirmed_by_artifact": False,
                "cache_key_scope": f"{matter}:{active_reranker}:unconnected",
                "response_summary": (
                    "Abstained — retrieval indexes and research output artifacts are not connected. "
                    "VAIDH does not fabricate legal holdings, passages, or citations."
                ),
                "supporting_evidence": [],
                "opposing_or_limiting_evidence": [],
                "missing_information": [
                    "BM25 and dense retrieval index artifacts not connected.",
                    f"Reranker configuration '{active_reranker}' validation artifact not connected.",
                    "Evidence registry (Task 9) not connected for citation resolution.",
                ],
                "limitations": [
                    "Evidence-first abstention enforced whenever backing artifacts are unavailable."
                ],
                "graph": {
                    "requested": include_graph,
                    "status": "unavailable",
                    "message": "No source-backed graph path verified because graph artifacts are not connected.",
                    "edges": [],
                },
                "diagnostics": {
                    "bm25": "Not loaded (index artifact missing)",
                    "dense": "Not loaded (index artifact missing)",
                    "rrf": "Not executed",
                    "reranker": f"{active_reranker} (unverified — artifact missing)",
                    "graph_expansion": "Unavailable" if include_graph else "Disabled",
                    "cache_hit": False,
                },
            }

        cached = self.cache.get(cache_key)
        if cached is not None:
            result = dict(cached)
            diag = dict(result.get("diagnostics", {}))
            diag["cache_hit"] = True
            result["diagnostics"] = diag
            return result

        # Filter precomputed or registry-backed results strictly by matter scope.
        raw_outputs = _extract_list(
            self.store.data.get("research_outputs"), "results", "queries", "records", "items"
        )
        matched_entry: Optional[Dict[str, Any]] = None
        if clean_query:
            q_lower = clean_query.lower()
            for item in raw_outputs:
                qid = str(item.get("query_id") or "").strip().lower()
                qtext = str(item.get("query") or "").strip().lower()
                is_exact = (qid and qid == q_lower) or (qtext and qtext == q_lower)
                is_meaningful_sub = len(q_lower) >= 4 and (q_lower in qtext)
                if (is_exact or is_meaningful_sub) and is_record_allowed(matter, item):
                    matched_entry = item
                    break

        if matched_entry is None:
            # Also try keyword matching authorized evidence registry records safely.
            raw_sources = _extract_list(
                self.store.data.get("evidence_registry"), "records", "sources", "items"
            )
            authorized_sources = filter_authorized_records(matter, raw_sources)
            hits = []
            if clean_query:
                terms = [t for t in clean_query.lower().split() if len(t) > 2]
                for src in authorized_sources:
                    blob = f"{src.get('title', '')} {src.get('text', '')} {src.get('passage', '')}".lower()
                    score = sum(1 for t in terms if t in blob)
                    if score <= 0:
                        continue
                    if court and not _text_matches(src.get("court"), court):
                        continue
                    if doc_type and not _text_matches(src.get("doc_type") or src.get("type"), doc_type):
                        continue
                    if date_filter and not _text_matches(src.get("date"), date_filter):
                        continue
                    hits.append((score, src))
            hits.sort(key=lambda pair: pair[0], reverse=True)
            supporting = [
                {
                    "title": s.get("title") or s.get("source_id") or "Source Passage",
                    "source_id": s.get("source_id") or s.get("id"),
                    "matter_id": record_matter_tag(s),
                    "document_id": s.get("document_id"),
                    "version_id": s.get("version_id") or s.get("version"),
                    "locator": s.get("locator") or s.get("page") or s.get("span"),
                    "passage": s.get("passage") or s.get("text") or "",
                    "rank": idx + 1,
                    "score_label": "Lexical term overlap (no neural reranker loaded)",
                    "score": score,
                }
                for idx, (score, s) in enumerate(hits[:10])
            ]
            result = {
                "matter_id": matter,
                "status": "connected" if supporting else "insufficient_evidence",
                "abstained": not bool(supporting),
                "query": clean_query,
                "method": method,
                "reranker_config": active_reranker,
                "reranker_confirmed_by_artifact": idx_status.status == "connected",
                "cache_key_scope": cache_key.to_key()[:16],
                "response_summary": (
                    f"Matched {len(supporting)} authorized passage(s) from the evidence registry. "
                    "Retrieved text is presented for review and is not a definitive legal conclusion."
                    if supporting
                    else "Abstained — insufficient authorized evidence matched this query."
                ),
                "supporting_evidence": supporting,
                "opposing_or_limiting_evidence": [],
                "missing_information": (
                    [] if supporting else ["No matching authorized passages found in connected artifacts."]
                ),
                "limitations": [
                    "Dense/neural reranker inference requires local model runtime and indexes."
                ],
                "graph": {
                    "requested": include_graph,
                    "status": "unverified",
                    "message": "No source-backed graph path verified for this query.",
                    "edges": [],
                },
                "diagnostics": {
                    "bm25": "Lexical fallback scan on authorized registry" if authorized_sources else "Unavailable",
                    "dense": "Not loaded in stdlib server",
                    "rrf": "Not executed",
                    "reranker": f"{active_reranker}",
                    "graph_expansion": "No verified edges" if include_graph else "Disabled",
                    "cache_hit": False,
                },
            }
            self.cache.set(cache_key, result)
            self._record_audit(matter, "research_query", clean_query[:60] or "empty", f"hits={len(supporting)}")
            return result

        def _apply_evidence_facets(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            out = []
            for entry in filter_authorized_records(matter, items):
                if court and not _text_matches(entry.get("court"), court):
                    continue
                if doc_type and not _text_matches(entry.get("doc_type") or entry.get("type"), doc_type):
                    continue
                if date_filter and not _text_matches(entry.get("date"), date_filter):
                    continue
                out.append(entry)
            return out

        supporting = _apply_evidence_facets(matched_entry.get("supporting_evidence", []))
        opposing = _apply_evidence_facets(matched_entry.get("opposing_or_limiting_evidence", []))
        graph_edges = filter_authorized_records(matter, matched_entry.get("graph_edges", [])) if include_graph else []

        abstained = bool(matched_entry.get("abstained", not supporting))
        summary = matched_entry.get("response_summary") or "Evidence passages retrieved for review."
        if not supporting and (court or doc_type or date_filter):
            abstained = True
            summary = "Abstained — no authorized evidence matched the active court/date/document-type filters."

        result = {
            "matter_id": matter,
            "status": "connected" if supporting else "insufficient_evidence",
            "abstained": abstained,
            "query": clean_query,
            "method": method,
            "reranker_config": active_reranker,
            "reranker_confirmed_by_artifact": idx_status.status == "connected",
            "cache_key_scope": cache_key.to_key()[:16],
            "response_summary": summary,
            "supporting_evidence": supporting,
            "opposing_or_limiting_evidence": opposing,
            "missing_information": list(matched_entry.get("missing_information", [])),
            "limitations": list(matched_entry.get("limitations", [])),
            "graph": {
                "requested": include_graph,
                "status": "verified" if graph_edges else "no_verified_path",
                "message": (
                    f"{len(graph_edges)} source-backed relationship(s) verified."
                    if graph_edges
                    else "No verified source-backed graph path available for this query."
                ),
                "edges": graph_edges,
            },
            "diagnostics": {
                **(matched_entry.get("diagnostics") or {}),
                "reranker": active_reranker,
                "cache_hit": False,
            },
        }
        self.cache.set(cache_key, result)
        self._record_audit(matter, "research_query", clean_query[:60] or "empty", "matched_precomputed")
        return result

    # ------------------------------------------------------------------
    # 4. Evidence Review & Claim Verification
    # ------------------------------------------------------------------
    def get_evidence_review(self, matter_id: str, selected_version: Optional[str] = None) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["claim_verification"]

        effective_version = selected_version or ("v2" if matter == "client_a" else None)
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "selected_version": effective_version,
                "available_versions": ["v2", "v1"] if matter == "client_a" else [],
                "newer_version_notice": (
                    "Viewing historical v1. Client A current response defaults to v2."
                    if (matter == "client_a" and effective_version == "v1")
                    else None
                ),
                "reason": (
                    "Claim verification and payment comparison artifacts are not connected. "
                    "Amounts, dates, statuses, and the nine claim outcomes are never hardcoded or invented."
                ),
                "expected_artifacts": status.expected_candidates,
                "payment_comparison": {
                    "available": False,
                    "petition_payment_date": "Not stated",
                    "rows": [],
                    "version_differences": [],
                },
                "claims": [],
                "claim_policy": {
                    "expected_claim_count": 9,
                    "allowed_outcomes": ["Supported", "Unsupported", "Needs Review"],
                    "missing_date_rule": "Petition payment date remains null / 'Not stated' when absent; never inferred.",
                    "uncertainty_rule": "Uncertain claims (including C07–C09) remain 'Needs Review' unless source evidence warrants reclassification.",
                },
            }

        payload = self.store.data.get("claim_verification")
        raw_claims = _extract_list(payload, "claims", "checks", "records", "items")
        authorized_claims = filter_authorized_records(matter, raw_claims)
        raw_payments = _extract_list(payload, "payment_comparison", "payments")
        authorized_payments = filter_authorized_records(matter, raw_payments)

        if effective_version:
            ver_payments = [
                p for p in authorized_payments
                if not p.get("version_id") or str(p.get("version_id")).lower() == effective_version.lower()
            ]
        else:
            ver_payments = authorized_payments

        # Enforce missing petition date invariant.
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
            "available_versions": (
                sorted({str(p.get("version_id")) for p in authorized_payments if p.get("version_id")})
                or (["v2", "v1"] if matter == "client_a" else [])
            ),
            "newer_version_notice": (
                "Historical v1 selected. Client A current response defaults to v2; historical v1 citations remain immutable."
                if (matter == "client_a" and effective_version == "v1")
                else None
            ),
            "payment_comparison": {
                "available": bool(sanitized_payments),
                "rows": sanitized_payments,
                "version_differences": (
                    filter_authorized_records(matter, payload.get("version_differences", []))
                    if isinstance(payload, dict)
                    else []
                ),
            },
            "claims": authorized_claims,
            "claim_policy": {
                "expected_claim_count": 9,
                "allowed_outcomes": ["Supported", "Unsupported", "Needs Review"],
                "missing_date_rule": "Petition payment date remains null / 'Not stated' when absent; never inferred.",
                "uncertainty_rule": "Uncertain claims (including C07–C09) remain 'Needs Review' unless source evidence warrants reclassification.",
            },
        }

    # ------------------------------------------------------------------
    # 5. Meeting Intelligence & Minutes
    # ------------------------------------------------------------------
    def get_meetings(self, matter_id: str) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["meeting_outputs"]

        # Strict matter isolation: Client A meeting is ONLY within Client A scope.
        if matter != "client_a":
            return {
                "matter_id": matter,
                "status": "restricted_scope",
                "message": (
                    f"No authorized private meeting transcript exists in '{MATTER_LABELS[matter]}' scope. "
                    "Client A meeting transcripts, minutes, and action items are isolated strictly to Client A, "
                    "and public_eval meeting data is never exposed as public client evidence."
                ),
                "roles": list(MEETING_ROLES),
                "transcript_spans": [],
                "minutes": {},
                "model_evaluation": None,
            }

        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "message": (
                    "Meeting intelligence artifact is not connected in VAIDH_ARTIFACT_ROOT. "
                    "No synthetic transcript spans, predicted roles, owners, or deadlines are displayed."
                ),
                "expected_artifacts": status.expected_candidates,
                "roles": list(MEETING_ROLES),
                "transcript_spans": [],
                "minutes": {
                    "facts": [],
                    "discussions": [],
                    "decisions": [],
                    "required_documents": [],
                    "actions": [],
                    "risks": [],
                    "dates": [],
                },
                "model_evaluation": None,
                "policy_notes": [
                    "Missing action owners and deadlines must display 'Not stated'.",
                    "Revised or cancelled actions must retain their lineage.",
                    "public_eval meeting data is strictly excluded from Client A/B/Public evidence.",
                ],
            }

        payload = self.store.data.get("meeting_outputs")
        raw_spans = _extract_list(payload, "transcript_spans", "spans", "segments", "records")
        authorized_spans = [
            s for s in raw_spans
            if record_matter_tag(s) == "client_a"
        ]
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

        def _client_a_only(items: Any) -> List[Dict[str, Any]]:
            if not isinstance(items, list):
                return []
            return [x for x in items if isinstance(x, dict) and record_matter_tag(x) == "client_a"]

        return {
            "matter_id": matter,
            "status": "connected",
            "roles": list(MEETING_ROLES),
            "transcript_spans": authorized_spans,
            "minutes": {
                "facts": _client_a_only(minutes_src.get("facts", [])),
                "discussions": _client_a_only(minutes_src.get("discussions", [])),
                "decisions": _client_a_only(minutes_src.get("decisions", [])),
                "required_documents": _client_a_only(minutes_src.get("required_documents", [])),
                "actions": sanitized_actions,
                "risks": _client_a_only(minutes_src.get("risks", [])),
                "dates": _client_a_only(minutes_src.get("dates", [])),
            },
            "model_evaluation": payload.get("model_evaluation") if isinstance(payload, dict) else None,
        }

    # ------------------------------------------------------------------
    # 6. Evaluation & Dependability
    # ------------------------------------------------------------------
    def get_evaluation(self, matter_id: str) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["evaluation_report"]

        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "reason": (
                    "Task 11 regression and evaluation report is not connected. "
                    "Recall@5, MRR@5, reranker A/B comparisons, classifier per-class F1, "
                    "and cache benchmark timings are withheld rather than fabricated."
                ),
                "expected_artifacts": status.expected_candidates,
                "retrieval_metrics": None,
                "reranker_ab": None,
                "meeting_classifier_metrics": None,
                "claim_verification_metrics": None,
                "cache_benchmark": None,
                "isolation_checks": {
                    "backend_guard_active": True,
                    "public_eval_excluded": True,
                    "cache_counts_by_matter": self.cache.stats(),
                },
                "known_limitations": [
                    "Backend handoff package (Task 9 registry, Task 10 outputs, Task 11 report, retrieval indexes, and model checkpoints) is not present in this workspace.",
                    "Live neural reranking and meeting classifier inference cannot execute until model artifacts and dependencies are provided.",
                    "Design kit images are 435–440 px square excerpts from the supplied moodboard collage; display sizes are kept restrained to preserve clarity.",
                ],
            }

        payload = self.store.data.get("evaluation_report")
        return {
            "matter_id": matter,
            "status": "connected",
            "report": payload if isinstance(payload, dict) else {"raw": payload},
            "isolation_checks": {
                "backend_guard_active": True,
                "public_eval_excluded": True,
                "cache_counts_by_matter": self.cache.stats(),
            },
        }

    # ------------------------------------------------------------------
    # 7. Sources & Audit Trail
    # ------------------------------------------------------------------
    def get_sources(
        self,
        matter_id: str,
        query: str = "",
        offset: int = 0,
        limit: int = 25,
    ) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["evidence_registry"]
        safe_limit = max(1, min(limit, 100))
        safe_offset = max(0, offset)

        with self._audit_lock:
            audit_log = [
                e for e in self._audit_events
                if e["matter_id"] in ("system", matter)
            ][-30:]
        audit_log.reverse()

        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "reason": (
                    "Task 9 unified evidence registry is not connected. "
                    "No fabricated source IDs, passages, or offsets are returned."
                ),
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
            authorized = [
                s for s in authorized
                if _text_matches(s.get("source_id"), query)
                or _text_matches(s.get("document_id"), query)
                or _text_matches(s.get("title"), query)
                or _text_matches(s.get("text") or s.get("passage"), query)
            ]

        page = authorized[safe_offset:safe_offset + safe_limit]
        return {
            "matter_id": matter,
            "status": "connected",
            "total": len(authorized),
            "offset": safe_offset,
            "limit": safe_limit,
            "sources": page,
            "audit_log": audit_log,
        }

    def resolve_source(self, matter_id: str, source_id: str, version_id: Optional[str] = None) -> Dict[str, Any]:
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["evidence_registry"]
        if status.status != "connected":
            return {
                "matter_id": matter,
                "status": "unavailable",
                "source_id": source_id,
                "reason": "Evidence registry artifact is not connected.",
            }

        raw_sources = _extract_list(self.store.data.get("evidence_registry"), "records", "sources", "items")
        matches = [
            s for s in raw_sources
            if str(s.get("source_id") or s.get("id") or "") == source_id
        ]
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
            result["newer_version_notice"] = (
                "Historical immutable v1 citation. Client A current response defaults to v2."
            )
        self._record_audit(matter, "resolve_source", source_id, f"version={ver or 'unspecified'}")
        return {"matter_id": matter, "status": "connected", "source": result}

    def export_scoped_audit(self, matter_id: str) -> Dict[str, Any]:
        """Export only records authorized for `matter_id`."""
        matter = normalize_matter(matter_id)
        status = self.store.get_status_map()["evidence_registry"]
        raw_sources = (
            _extract_list(self.store.data.get("evidence_registry"), "records", "sources", "items")
            if status.status == "connected"
            else []
        )
        authorized_sources = filter_authorized_records(matter, raw_sources)
        docs = self.get_documents(matter)
        with self._audit_lock:
            audit_log = [
                e for e in self._audit_events
                if e["matter_id"] in ("system", matter)
            ][-200:]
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
