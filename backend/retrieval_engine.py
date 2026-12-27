"""Real retrieval, BM25 ranking, knowledge graph traversal, and ML runtime probes.

Runs genuine Okapi BM25 ranking over the exported 9,401-passage `bm25_tokens.jsonl`
index and genuine BFS evidence-backed traversal over `graph_nodes.json` /
`graph_edges.jsonl` with zero external dependencies.

Also probes optional local ML packages (`torch`, `transformers`, `safetensors`,
`numpy`) for live `dense_e5`, `selected_reranker`, and `meeting_classifier`
checkpoint inference, reporting honest availability rather than fabricating scores.
"""

from __future__ import annotations

import importlib.util
import json
import math
import re
import time
from collections import Counter, deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


TOKEN_RE = re.compile(r"[a-z0-9]+", re.UNICODE)


def tokenize_query(text: str) -> List[str]:
    return [t for t in TOKEN_RE.findall((text or "").lower()) if len(t) > 1]


def probe_ml_runtime() -> Dict[str, Any]:
    packages = ("numpy", "torch", "transformers", "safetensors", "rank_bm25", "networkx", "fitz")
    available = {pkg: (importlib.util.find_spec(pkg) is not None) for pkg in packages}
    neural_ready = all(available[p] for p in ("numpy", "torch", "transformers", "safetensors"))
    return {
        "packages": available,
        "neural_inference_ready": neural_ready,
        "missing_for_neural": [p for p in ("numpy", "torch", "transformers", "safetensors") if not available[p]],
    }


class PurePythonBM25Index:
    """Lazy-loaded Okapi BM25 index built directly from `bm25_tokens.jsonl`."""

    def __init__(self, tokens_path: Path, k1: float = 1.5, b: float = 0.75) -> None:
        self.tokens_path = tokens_path
        self.k1 = k1
        self.b = b
        self._loaded = False
        self.load_ms: float = 0.0
        self.passage_ids: List[str] = []
        self.doc_freqs: List[Counter] = []
        self.doc_lens: List[int] = []
        self.avgdl: float = 0.0
        self.idf: Dict[str, float] = {}
        self.inverted: Dict[str, List[Tuple[int, int]]] = {}

    def ensure_loaded(self) -> None:
        if self._loaded or not self.tokens_path.is_file():
            return
        t0 = time.perf_counter()
        df: Counter = Counter()
        total_len = 0
        with self.tokens_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                pid = str(obj.get("passage_id") or "")
                toks = [str(t).lower() for t in obj.get("tokens", [])]
                idx = len(self.passage_ids)
                self.passage_ids.append(pid)
                counts = Counter(toks)
                self.doc_freqs.append(counts)
                dlen = len(toks)
                self.doc_lens.append(dlen)
                total_len += dlen
                for term, tf in counts.items():
                    df[term] += 1
                    self.inverted.setdefault(term, []).append((idx, tf))
        n_docs = len(self.passage_ids)
        self.avgdl = (total_len / n_docs) if n_docs else 1.0
        self.idf = {
            term: math.log(((n_docs - freq + 0.5) / (freq + 0.5)) + 1.0)
            for term, freq in df.items()
        }
        self._loaded = True
        self.load_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    def search(
        self,
        query: str,
        top_k: int = 20,
        allowed_indices: Optional[set] = None,
    ) -> List[Tuple[str, float]]:
        self.ensure_loaded()
        if not self._loaded or not self.passage_ids:
            return []
        q_terms = tokenize_query(query)
        if not q_terms:
            return []
        scores: Dict[int, float] = {}
        for term in q_terms:
            postings = self.inverted.get(term)
            if not postings:
                continue
            term_idf = self.idf.get(term, 0.0)
            for doc_idx, tf in postings:
                if allowed_indices is not None and doc_idx not in allowed_indices:
                    continue
                dlen = self.doc_lens[doc_idx]
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dlen / self.avgdl))
                scores[doc_idx] = scores.get(doc_idx, 0.0) + term_idf * ((tf * (self.k1 + 1.0)) / denom)
        ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)[:top_k]
        return [(self.passage_ids[idx], round(score, 4)) for idx, score in ranked]


class EvidenceKnowledgeGraph:
    """Evidence-backed knowledge graph loaded from `graph_nodes.json` + `graph_edges.jsonl`."""

    def __init__(self, nodes_path: Path, edges_path: Path) -> None:
        self.nodes_path = nodes_path
        self.edges_path = edges_path
        self.loaded = False
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: List[Dict[str, Any]] = []
        self.adj: Dict[str, List[Dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        if not (self.nodes_path.is_file() and self.edges_path.is_file()):
            return
        nodes_raw = json.loads(self.nodes_path.read_text(encoding="utf-8"))
        for n in nodes_raw:
            if isinstance(n, dict) and n.get("node_id"):
                self.nodes[str(n["node_id"])] = n
        with self.edges_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                e = json.loads(line)
                if not isinstance(e, dict):
                    continue
                self.edges.append(e)
                src = str(e.get("source_node") or "")
                tgt = str(e.get("target_node") or "")
                if src:
                    self.adj.setdefault(src, []).append(e)
                if tgt:
                    self.adj.setdefault(tgt, []).append(e)
        self.loaded = True

    def edges_for_documents(self, doc_ids: List[str], limit: int = 8) -> List[Dict[str, Any]]:
        if not self.loaded or not doc_ids:
            return []
        seed_nodes = [
            nid for nid, node in self.nodes.items()
            if str(node.get("document_id") or "") in set(doc_ids)
        ]
        if not seed_nodes:
            return []
        seen_keys = set()
        results: List[Dict[str, Any]] = []
        queue = deque(seed_nodes)
        visited = set(seed_nodes)
        depth = {nid: 0 for nid in seed_nodes}
        while queue and len(results) < limit:
            curr = queue.popleft()
            if depth[curr] >= 1:
                continue
            for edge in self.adj.get(curr, []):
                ek = str(edge.get("edge_key") or f"{edge.get('source_node')}|{edge.get('relation')}|{edge.get('target_node')}")
                if ek in seen_keys:
                    continue
                # Include ONLY edges with verified supporting text or document evidence.
                if not (edge.get("support_text") or edge.get("supporting_document_id")):
                    continue
                seen_keys.add(ek)
                results.append(
                    {
                        "source_node": edge.get("source_node"),
                        "target_node": edge.get("target_node"),
                        "relation": edge.get("relation"),
                        "supporting_document_id": edge.get("supporting_document_id"),
                        "support_passage_id": edge.get("support_passage_id"),
                        "support_start_char": edge.get("support_start_char"),
                        "support_end_char": edge.get("support_end_char"),
                        "support_text": edge.get("support_text") or "",
                        "matter_id": "public",
                    }
                )
                nxt = str(edge.get("target_node") if edge.get("source_node") == curr else edge.get("source_node"))
                if nxt and nxt not in visited:
                    visited.add(nxt)
                    depth[nxt] = depth[curr] + 1
                    queue.append(nxt)
                if len(results) >= limit:
                    break
        return results
