"""Optional server-side Jev API client with zero-restart `.env` auto-reload.

Activates automatically as soon as `JEV_API_KEY` + `JEV_ENDPOINT` are pasted
into `.env` (with `JEV_ENABLED=auto` or `true`). Never transmits full private
Client A or Client B document text.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

from backend.config import AppConfig, get_live_setting


class JevClient:
    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def _creds(self) -> Dict[str, Any]:
        mode_flag = get_live_setting("JEV_ENABLED", "auto").lower()
        api_key = get_live_setting("JEV_API_KEY", "")
        endpoint = get_live_setting("JEV_ENDPOINT", "")
        disabled = mode_flag in ("false", "0", "no", "off")
        valid_key = bool(api_key) and not api_key.upper().startswith("PASTE_YOUR_")
        valid_endpoint = (
            bool(endpoint)
            and not endpoint.upper().startswith("PASTE_YOUR_")
            and endpoint.lower().startswith(("http://", "https://"))
        )
        configured = (not disabled) and valid_key and valid_endpoint
        return {
            "mode_flag": mode_flag,
            "api_key": api_key if valid_key else "",
            "endpoint": endpoint if valid_endpoint else "",
            "disabled": disabled,
            "configured": configured,
        }

    def status(self) -> Dict[str, Any]:
        c = self._creds()
        if c["disabled"]:
            state = "disabled"
        elif c["configured"]:
            state = "active"
        elif c["api_key"] and not c["endpoint"]:
            state = "missing_endpoint"
        elif c["endpoint"] and not c["api_key"]:
            state = "missing_api_key"
        else:
            state = "awaiting_api_key"
        return {
            "jev_enabled": c["mode_flag"],
            "configured": c["configured"],
            "mode": state,
            "auto_reload": True,
            "privacy_policy": "Private Client A/B full document text is never transmitted externally by default.",
        }

    def evaluate_metadata(self, safe_summary: Dict[str, Any], timeout_s: float = 4.0) -> Optional[Dict[str, Any]]:
        c = self._creds()
        if not c["configured"]:
            return None
        payload = {
            "document_id": safe_summary.get("document_id"),
            "version_id": safe_summary.get("version_id"),
            "language": safe_summary.get("language"),
            "doc_type_hint": safe_summary.get("doc_type"),
            "native_quality": safe_summary.get("native_quality"),
            "review_required": bool(safe_summary.get("review_required")),
        }
        try:
            req = Request(
                c["endpoint"],
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "VAIDH-Legal-Intelligence/1.0",
                    "Authorization": f"Bearer {c['api_key']}",
                },
                method="POST",
            )
            with urlopen(req, timeout=timeout_s) as resp:
                if resp.status != 200:
                    return None
                return json.loads(resp.read().decode("utf-8"))
        except (URLError, TimeoutError, ValueError, OSError):
            return None
