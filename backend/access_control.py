"""Matter-level access control and matter-aware cache keys for VAIDH.

Security invariants enforced on the backend (never UI-only):
- Public records may be viewed from `client_a`, `client_b`, and `public`.
- `client_a` private records, transcripts, minutes, derived outputs, and caches
  must never be visible when active scope is `client_b` or `public`.
- `client_b` private records must never be visible when active scope is
  `client_a` or `public`.
- `public_eval` meeting evaluation records must never be treated as public
  client evidence.
- Cache keys always include matter_id, document/version identifiers, and
  index/model identity.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, List, Optional, Tuple


VALID_MATTERS: Tuple[str, ...] = ("client_a", "client_b", "public")

MATTER_LABELS: Dict[str, str] = {
    "client_a": "Client A",
    "client_b": "Client B",
    "public": "Public Library",
}

MATTER_DESCRIPTIONS: Dict[str, str] = {
    "client_a": "Private Client A matter scope plus shared Public Library legal corpus.",
    "client_b": "Private Client B matter scope plus shared Public Library legal corpus.",
    "public": "Shared public legal corpus only. Private client documents and meetings are excluded.",
}

MATTER_ALLOWED_VISIBILITY: Dict[str, FrozenSet[str]] = {
    "client_a": frozenset({"public", "shared", "client_a"}),
    "client_b": frozenset({"public", "shared", "client_b"}),
    "public": frozenset({"public", "shared"}),
}


class MatterAccessError(PermissionError):
    """Raised when a request attempts to access data outside its matter scope."""


def normalize_matter(matter_id: Optional[str]) -> str:
    if not matter_id:
        raise ValueError("matter_id is required.")
    value = matter_id.strip().lower().replace(" ", "_")
    aliases = {
        "a": "client_a",
        "clienta": "client_a",
        "client_a": "client_a",
        "b": "client_b",
        "clientb": "client_b",
        "client_b": "client_b",
        "public_library": "public",
        "public": "public",
        "shared": "public",
    }
    normalized = aliases.get(value)
    if normalized not in VALID_MATTERS:
        raise ValueError(
            f"Invalid matter_id '{matter_id}'. Expected one of: {', '.join(VALID_MATTERS)}."
        )
    return normalized


def record_matter_tag(record: Dict[str, Any]) -> str:
    """Resolve the canonical scope owner of an arbitrary artifact record."""
    raw = str(
        record.get("matter_id")
        or record.get("matter")
        or record.get("scope")
        or record.get("visibility")
        or "public"
    ).strip().lower().replace(" ", "_")
    if raw in ("public_eval", "eval_only", "benchmark_eval"):
        return "public_eval"
    if raw in ("client_a", "clienta", "a", "private_a"):
        return "client_a"
    if raw in ("client_b", "clientb", "b", "private_b"):
        return "client_b"
    if raw in ("public", "shared", "public_library", "global"):
        return "public"
    # Fail closed: unknown visibility is never silently exposed to other matters.
    return f"restricted:{raw}"


def is_record_allowed(active_matter: str, record: Dict[str, Any]) -> bool:
    """Check whether `active_matter` is authorized to read `record`."""
    matter = normalize_matter(active_matter)
    owner = record_matter_tag(record)
    # Never expose public_eval meeting records as public client evidence.
    if owner == "public_eval":
        return False
    allowed = MATTER_ALLOWED_VISIBILITY[matter]
    if owner in allowed:
        return True
    return False


def assert_record_allowed(active_matter: str, record: Dict[str, Any], resource_label: str = "resource") -> None:
    if not is_record_allowed(active_matter, record):
        owner = record_matter_tag(record)
        raise MatterAccessError(
            f"Access denied: {resource_label} belongs to '{owner}' and cannot be accessed under '{active_matter}'."
        )


def filter_authorized_records(active_matter: str, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    matter = normalize_matter(active_matter)
    return [r for r in records if is_record_allowed(matter, r)]


@dataclass(frozen=True)
class MatterCacheKey:
    """Immutable cache key scoped by matter, document, version, index, and model."""

    matter_id: str
    operation: str
    document_id: str = ""
    version_id: str = ""
    index_id: str = ""
    model_id: str = ""
    query_digest: str = ""

    def to_key(self) -> str:
        payload = {
            "matter_id": normalize_matter(self.matter_id),
            "operation": self.operation,
            "document_id": self.document_id,
            "version_id": self.version_id,
            "index_id": self.index_id,
            "model_id": self.model_id,
            "query_digest": self.query_digest,
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ScopedCache:
    """Matter-isolated in-memory cache that prevents cross-client leakage."""

    def __init__(self) -> None:
        self._store: Dict[str, Dict[str, Any]] = {}

    def get(self, key: MatterCacheKey) -> Optional[Any]:
        entry = self._store.get(key.to_key())
        if entry is None:
            return None
        if entry["matter_id"] != normalize_matter(key.matter_id):
            return None
        return entry["value"]

    def set(self, key: MatterCacheKey, value: Any) -> None:
        self._store[key.to_key()] = {
            "matter_id": normalize_matter(key.matter_id),
            "operation": key.operation,
            "value": value,
        }

    def clear_matter(self, matter_id: str) -> int:
        matter = normalize_matter(matter_id)
        to_delete = [k for k, v in self._store.items() if v["matter_id"] == matter]
        for k in to_delete:
            del self._store[k]
        return len(to_delete)

    def clear_all(self) -> None:
        self._store.clear()

    def stats(self) -> Dict[str, int]:
        counts: Dict[str, int] = {m: 0 for m in VALID_MATTERS}
        for v in self._store.values():
            m = v["matter_id"]
            counts[m] = counts.get(m, 0) + 1
        return counts
