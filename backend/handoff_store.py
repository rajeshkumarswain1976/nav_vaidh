"""Loader for the frozen `VAIDH_APP_DATA` v1.0.0 backend handoff bundle.

Strictly enforces the privacy layout specified in `APP_CONTRACT.json`:
- `shared_public/` may be combined with ONLY the selected matter's folder.
- `matters/matter-a/` and `matters/matter-b/` are loaded separately and never
  concatenated into one combined client-facing registry or cache.
- Never loads `task9_evidence_registry/registry/unified_evidence_registry.jsonl`
  for browser-facing endpoints.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.retrieval_engine import EvidenceKnowledgeGraph, PurePythonBM25Index, probe_ml_runtime


def _read_json(path: Path) -> Optional[Any]:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    out: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    out.append(obj)
            except json.JSONDecodeError:
                continue
    return out


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


class HandoffBundle:
    """Thread-safe lazy holder for the real `VAIDH_APP_DATA` handoff package."""

    def __init__(self, root: Optional[Path]) -> None:
        self.root = root
        self.is_handoff = bool(root and (root / "APP_CONTRACT.json").is_file())
        self.load_ms: float = 0.0
        self.ml_runtime = probe_ml_runtime()
        self.contract: Dict[str, Any] = {}
        self.package_validation: Dict[str, Any] = {}
        self.artifact_manifest: Dict[str, Any] = {}
        self.export_counts: Dict[str, Any] = {}
        self.startup_warnings: List[str] = []

        # Shared public data
        self.public_docs: List[Dict[str, Any]] = []
        self.public_pdf_pages: List[Dict[str, Any]] = []
        self.public_entities: List[Dict[str, Any]] = []
        self.public_registry: List[Dict[str, Any]] = []
        self.public_registry_by_id: Dict[str, Dict[str, Any]] = {}
        self.public_queries: List[Dict[str, Any]] = []
        self.public_query_results: List[Dict[str, Any]] = []
        self.research_q09: Optional[Dict[str, Any]] = None
        self.hindi_review: Optional[Dict[str, Any]] = None
        self.hindi_native_text: str = ""
        self.hindi_ocr_candidate_text: str = ""
        self.duplicate_report: Optional[Dict[str, Any]] = None
        self.ocr_cer_report: Optional[Dict[str, Any]] = None
        self.graph_path_audit: Optional[Dict[str, Any]] = None

        # Passage map & BM25 & Graph (lazy BM25 load for fast startup)
        self.passages_by_id: Dict[str, Dict[str, Any]] = {}
        self.bm25: Optional[PurePythonBM25Index] = None
        self.graph: Optional[EvidenceKnowledgeGraph] = None

        # Matter A strictly isolated container
        self.matter_a_manifest: Dict[str, Any] = {}
        self.matter_a_pdf_pages: List[Dict[str, Any]] = []
        self.matter_a_entities: List[Dict[str, Any]] = []
        self.matter_a_registry: List[Dict[str, Any]] = []
        self.matter_a_registry_by_id: Dict[str, Dict[str, Any]] = {}
        self.matter_a_payment_status: Optional[Dict[str, Any]] = None
        self.matter_a_payment_facts: Optional[Dict[str, Any]] = None
        self.matter_a_payment_comparison: List[Dict[str, str]] = []
        self.matter_a_claims: List[Dict[str, Any]] = []
        self.matter_a_claim_metrics: Optional[Dict[str, Any]] = None
        self.matter_a_research_q10: Optional[Dict[str, Any]] = None
        self.matter_a_meeting_text: str = ""
        self.matter_a_meeting_roles: List[Dict[str, str]] = []
        self.matter_a_minutes: Optional[Dict[str, Any]] = None

        # Matter B strictly isolated container
        self.matter_b_manifest: Dict[str, Any] = {}
        self.matter_b_pdf_pages: List[Dict[str, Any]] = []
        self.matter_b_entities: List[Dict[str, Any]] = []
        self.matter_b_registry: List[Dict[str, Any]] = []
        self.matter_b_registry_by_id: Dict[str, Dict[str, Any]] = {}

        # Reports & training diagnostics
        self.reports: Dict[str, Any] = {}
        self.pdf_paths: Dict[Tuple[str, str, str], Path] = {}  # (matter, doc_id, version_id) -> Path

        if self.is_handoff:
            self._load()

    def _index_registry(self, rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        idx: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            eid = str(r.get("evidence_id") or "")
            sid = str(r.get("source_id") or "")
            if eid:
                idx[eid] = r
            if sid and sid not in idx:
                idx[sid] = r
            ver = str(r.get("version_id") or "")
            if sid and ver:
                idx[f"{sid}@{ver}"] = r
        return idx

    def _register_pdfs(self, matter_key: str, folder: Path, page_rows: List[Dict[str, Any]]) -> None:
        if not folder.is_dir():
            return
        by_basename = {p.name.lower(): p.resolve() for p in folder.glob("*.pdf")}
        for row in page_rows:
            rel = str(row.get("relative_path") or "")
            bname = Path(rel).name.lower() if rel else ""
            if bname in by_basename:
                doc_id = str(row.get("document_id") or "")
                ver_id = str(row.get("version_id") or "v1")
                if doc_id:
                    self.pdf_paths[(matter_key, doc_id, ver_id)] = by_basename[bname]

    def _load(self) -> None:
        assert self.root is not None
        t0 = time.perf_counter()
        self.contract = _read_json(self.root / "APP_CONTRACT.json") or {}
        pkg_val_path = self.root.parent / "PACKAGE_VALIDATION.json"
        self.package_validation = _read_json(pkg_val_path) or {}
        self.artifact_manifest = _read_json(self.root / "artifact_manifest.json") or {}
        self.export_counts = _read_json(self.root / "provenance/export_counts.json") or {}

        # Shared public
        sp = self.root / "shared_public"
        self.public_docs = _read_jsonl(sp / "data/corpus_documents.jsonl")
        self.public_pdf_pages = _read_jsonl(sp / "data/processed_pdf_pages.jsonl")
        self.public_entities = _read_jsonl(sp / "data/entity_mentions.jsonl")
        self.public_registry = _read_jsonl(sp / "data/evidence_registry.jsonl")
        self.public_registry_by_id = self._index_registry(self.public_registry)
        self.public_queries = _read_jsonl(sp / "data/public_queries.jsonl")
        self.public_query_results = _read_jsonl(sp / "data/public_query_results.jsonl")
        self.research_q09 = _read_json(sp / "data/research_Q09.json")
        self.hindi_review = _read_json(sp / "data/hindi_contract_act_page2_review.json")
        self.hindi_native_text = _read_text(sp / "data/hindi_contract_act_page2_native.txt")
        self.hindi_ocr_candidate_text = _read_text(sp / "data/hindi_contract_act_page2_ocr_candidate.txt")
        self.graph_path_audit = _read_json(sp / "data/graph_path_audit.json")
        self.duplicate_report = _read_json(self.root / "training/duplicate_report.json")
        self.ocr_cer_report = _read_json(self.root / "training/ocr_cer_report.json")
        self._register_pdfs("public", sp / "source_pdfs", self.public_pdf_pages)

        for p in _read_jsonl(sp / "data/passages.jsonl"):
            pid = str(p.get("passage_id") or "")
            if pid:
                self.passages_by_id[pid] = p

        # Lazy BM25 + Knowledge Graph
        bm25_tokens = sp / "indexes/bm25_tokens.jsonl"
        if bm25_tokens.is_file():
            self.bm25 = PurePythonBM25Index(bm25_tokens)
        self.graph = EvidenceKnowledgeGraph(sp / "graph/graph_nodes.json", sp / "graph/graph_edges.jsonl")

        # Matter A (strictly isolated)
        ma = self.root / "matters/matter-a"
        self.matter_a_manifest = _read_json(ma / "data/workspace_manifest.json") or {}
        self.matter_a_pdf_pages = _read_jsonl(ma / "data/processed_pdf_pages.jsonl")
        self.matter_a_entities = _read_jsonl(ma / "data/entity_mentions.jsonl")
        self.matter_a_registry = _read_jsonl(ma / "data/evidence_registry.jsonl")
        self.matter_a_registry_by_id = self._index_registry(self.matter_a_registry)
        self.matter_a_payment_status = _read_json(ma / "data/current_payment_status.json")
        self.matter_a_payment_facts = _read_json(ma / "data/payment_facts_by_version.json")
        self.matter_a_payment_comparison = _read_csv(ma / "data/payment_comparison_by_version.csv")
        self.matter_a_claims = _read_jsonl(ma / "data/claim_predictions.jsonl")
        self.matter_a_claim_metrics = _read_json(ma / "data/claim_metrics.json")
        self.matter_a_research_q10 = _read_json(ma / "data/research_Q10.json")
        self.matter_a_meeting_text = _read_text(ma / "meetings/client_a_meeting.txt")
        self.matter_a_meeting_roles = _read_csv(ma / "meetings/predicted_roles.csv")
        self.matter_a_minutes = _read_json(ma / "minutes/structured_minutes.json")
        self._register_pdfs("client_a", ma / "source_pdfs", self.matter_a_pdf_pages)

        # Matter B (strictly isolated)
        mb = self.root / "matters/matter-b"
        self.matter_b_manifest = _read_json(mb / "data/workspace_manifest.json") or {}
        self.matter_b_pdf_pages = _read_jsonl(mb / "data/processed_pdf_pages.jsonl")
        self.matter_b_entities = _read_jsonl(mb / "data/entity_mentions.jsonl")
        self.matter_b_registry = _read_jsonl(mb / "data/evidence_registry.jsonl")
        self.matter_b_registry_by_id = self._index_registry(self.matter_b_registry)
        self._register_pdfs("client_b", mb / "source_pdfs", self.matter_b_pdf_pages)

        # Reports
        rep = self.root / "reports"
        self.reports = {
            "release_gate": _read_json(rep / "release_gate.json"),
            "retrieval_summary": _read_json(sp / "data/retrieval_summary.json"),
            "reranker_public_summary": _read_json(sp / "data/reranker_public_summary.json"),
            "graph_summary": _read_json(sp / "data/graph_summary.json"),
            "graph_path_audit": self.graph_path_audit,
            "claim_metrics": self.matter_a_claim_metrics,
            "meeting_classifier_report": _read_json(rep / "meeting_classifier_report.json"),
            "meeting_model_comparison": _read_csv(rep / "meeting_model_comparison.csv"),
            "meeting_finetuned_per_class": _read_csv(rep / "meeting_finetuned_per_class.csv"),
            "cache_benchmark": _read_json(rep / "cache_benchmark.json"),
            "client_isolation_report": _read_json(rep / "client_isolation_report.json"),
            "export_privacy_audit": _read_json(rep / "export_privacy_audit.json"),
            "failure_diagnostic": _read_json(rep / "failure_diagnostic.json"),
            "acceptance_matrix": _read_json(rep / "acceptance_matrix.json"),
            "ocr_cer_report": self.ocr_cer_report,
            "duplicate_report": self.duplicate_report,
            "reranker_validation_selection": _read_csv(self.root / "training/reranker_validation_model_selection.csv"),
            "reranker_pair_validation": _read_json(self.root / "training/reranker_pair_validation_report.json"),
            "reranker_final_report": _read_json(self.root / "training/reranker_final_report.json"),
            "package_validation": self.package_validation,
            "artifact_manifest_summary": {
                "present": bool(self.artifact_manifest),
                "file_count": len(self.artifact_manifest.get("files", [])) if isinstance(self.artifact_manifest.get("files"), list) else 0,
                "bundle_version": self.package_validation.get("package_version") or self.contract.get("bundle_version") or "1.0.0",
            },
        }

        if not self.ml_runtime["neural_inference_ready"]:
            self.startup_warnings.append(
                "Optional neural ML packages not installed ("
                + ", ".join(self.ml_runtime["missing_for_neural"])
                + "). Real pure-Python BM25, graph traversal, PDF previews, and exported Q01–Q10 / claim / meeting results are LIVE; "
                "live re-encoding via dense_e5, selected_reranker, and meeting_classifier requires installing those packages."
            )
        has_manifest = bool(self.artifact_manifest) or bool(self.package_validation.get("original_task12_freeze_report_found", False))
        if not has_manifest:
            self.startup_warnings.append(
                "Original Task 12 freeze report / artifact manifest was not present in the handoff ZIP (confirmed in PACKAGE_VALIDATION.json; not fabricated)."
            )

        self.load_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    def artefact_statuses(self) -> List[Dict[str, Any]]:
        assert self.root is not None
        models_dir = self.root / "models"
        def _st(ok: bool, rel: str, count: Optional[int], label: str, cat: str, req: str) -> Dict[str, Any]:
            return {
                "id": rel.replace("/", "_"),
                "label": label,
                "category": cat,
                "required_for": req,
                "status": "connected" if ok else "missing",
                "relative_path": rel if ok else None,
                "record_count": count,
                "error": None,
                "expected_candidates": [rel],
            }
        return [
            _st(bool(self.contract), "APP_CONTRACT.json", len(self.contract), "Application Contract", "Core Contract", "API operations & semantic rules"),
            _st(bool(self.public_docs), "shared_public/data/corpus_documents.jsonl", len(self.public_docs), "Shared Public Legal Corpus", "Document Intelligence", "244 public statutes & judgments"),
            _st(bool(self.public_registry), "shared_public/data/evidence_registry.jsonl", len(self.public_registry), "Public Evidence Registry", "Sources & Audit Trail", "9,422 immutable public passages/sources"),
            _st(bool(self.bm25), "shared_public/indexes/bm25_tokens.jsonl", len(self.passages_by_id), "BM25 Index + 9,401 Passages", "Legal Research", "Real sparse retrieval over full corpus"),
            _st((models_dir / "dense_e5/model.safetensors").is_file(), "models/dense_e5/", None, "Dense E5 Checkpoint (weights on disk)", "Legal Research", "intfloat/multilingual-e5-base (requires torch/transformers for live encoding)"),
            _st((models_dir / "selected_reranker/model.safetensors").is_file(), "models/selected_reranker/", None, "Selected Reranker A_all_negatives (weights on disk)", "Legal Research", "Validation-selected cross-encoder"),
            _st(bool(self.graph and self.graph.loaded), "shared_public/graph/graph_edges.jsonl", len(self.graph.edges) if self.graph else 0, "Knowledge Graph", "Legal Research", "24 nodes, 52 evidence-backed edges"),
            _st(bool(self.matter_a_registry), "matters/matter-a/data/evidence_registry.jsonl", len(self.matter_a_registry), "Client A Private Workspace", "Matter A", "PDFs, payment comparison, 9 claims, Q10, meeting"),
            _st(bool(self.matter_b_registry), "matters/matter-b/data/evidence_registry.jsonl", len(self.matter_b_registry), "Client B Private Workspace", "Matter B", "Private PDFs & isolated registry"),
            _st((models_dir / "meeting_classifier/model.safetensors").is_file(), "models/meeting_classifier/", None, "12-Role Meeting Classifier (weights on disk)", "Meeting Intelligence", "Fine-tuned MiniLM-L12 checkpoint"),
            _st(bool(self.reports.get("release_gate")), "reports/release_gate.json", len(self.reports), "Task 11 Regression & Evaluation Reports", "Evaluation & Dependability", "Metrics, benchmarks, isolation & release gate"),
            _st(bool(self.hindi_review), "shared_public/data/hindi_contract_act_page2_review.json", 1, "Hindi Contract Act Page 2 OCR Review", "Document Intelligence", "Unaccepted OCR candidate flagged Review required"),
        ]
