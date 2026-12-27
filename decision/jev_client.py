"""Optional server-side Jev API client.

Strictly disabled unless `JEV_ENABLED=true` AND `JEV_API_KEY` + `JEV_ENDPOINT`
are configured. Never transmits full private Client A or Client B document text.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

from backend.config import AppConfig


class JevClient:
    def __init__(self, config: AppConfig) -> None:
        self.enabled = config.jev_enabled
        self.api_key = config.jev_api_key
        self.endpoint = config.jev_endpoint

    def status(self) -> Dict[str, Any]:
        return {
            "jev_enabled": self.enabled,
            "configured": bool(self.enabled and self.api_key and self.endpoint),
            "mode": (
                "active"
                if (self.enabled and self.api_key and self.endpoint)
                else ("disabled_by_default" if not self.enabled else "missing_credentials_fallback_local")
            ),
            "privacy_policy": "Private Client A/B full document text is never transmitted externally by default.",
        }

    def evaluate_metadata(self, safe_summary: Dict[str, Any], timeout_s: float = 4.0) -> Optional[Dict[str, Any]]:
        if not (self.enabled and self.api_key and self.endpoint):
            return None
        payload = {
            "document_id": safe_summary.get("document_id"),
            "version_id": safe_summary.get("version_id"),
            "language": safe_summary.get("language"),
            "doc_type_hint": safe_summary.get("doc_type"),
            "native_quality": safe_summary.get("native_quality"),
            "review_required": bool(safe_summary.get("review_required")),
        }
        req = Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urlopen(req, timeout=timeout_s) as resp:
                if resp.status != 200:
                    return None
                return json.loads(resp.read().decode("utf-8"))
        except (URLError, TimeoutError, ValueError, OSError):
            return None
