"""Optional server-side Groq client for evidence-constrained explanations.

Auto-activates as soon as `GROQ_API_KEY` is placed in `.env` — no server
restart required. Uses Python stdlib `urllib` (zero extra dependencies).

Guardrails:
- Never replaces BM25, dense retrieval, reranking, claim verification, or the
  12-role meeting classifier.
- Receives ONLY already-authorized evidence passages for the active matter.
- Prompt strictly forbids inventing facts, dates, payment statuses, or citations.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.config import get_live_setting


class GroqClient:
    _NON_CHAT_HINTS = ("whisper", "tts", "orpheus", "guard", "prompt-guard", "embed", "audio", "playai")
    _PREFERRED_ORDER = (
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "meta-llama/llama-4-maverick-17b-128e-instruct",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "qwen/qwen3-32b",
        "gemma2-9b-it",
    )

    def _headers(self, api_key: str) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "VAIDH-Legal-Intelligence/1.0",
            "Authorization": f"Bearer {api_key}",
        }

    def _pick_available_chat_model(self, api_key: str, base_url: str, timeout_s: float = 10.0) -> Optional[str]:
        models_url = base_url.rsplit("/chat/completions", 1)[0] + "/models" if "/chat/completions" in base_url else "https://api.groq.com/openai/v1/models"
        req = Request(models_url, headers=self._headers(api_key), method="GET")
        try:
            with urlopen(req, timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, ValueError, OSError):
            return None
        ids = [
            str(m.get("id") or "")
            for m in (data.get("data") or [])
            if isinstance(m, dict) and m.get("id") and m.get("active", True) is not False
        ]
        chat_ids = [mid for mid in ids if not any(bad in mid.lower() for bad in self._NON_CHAT_HINTS)]
        if not chat_ids:
            return None
        for pref in self._PREFERRED_ORDER:
            if pref in chat_ids:
                return pref
        return chat_ids[0]

    def _post_completion(self, api_key: str, base_url: str, body: Dict[str, Any], timeout_s: float) -> Dict[str, Any]:
        req = Request(base_url, data=json.dumps(body).encode("utf-8"), headers=self._headers(api_key), method="POST")
        with urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def status(self) -> Dict[str, Any]:
        mode_flag = get_live_setting("GROQ_ENABLED", "auto").lower()
        api_key = get_live_setting("GROQ_API_KEY", "")
        base_url = get_live_setting("GROQ_BASE_URL", "https://api.groq.com/openai/v1/chat/completions")
        model = get_live_setting("GROQ_MODEL", "llama-3.3-70b-versatile")
        explicitly_disabled = mode_flag in ("false", "0", "no", "off")
        configured = (not explicitly_disabled) and bool(api_key) and bool(base_url)

        if explicitly_disabled:
            state = "disabled"
        elif configured:
            state = "active"
        else:
            state = "awaiting_api_key"

        return {
            "provider": "groq",
            "groq_enabled": mode_flag,
            "configured": configured,
            "model": model,
            "mode": state,
            "auto_reload": True,
            "policy": "Optional evidence-constrained explanation only; never overrides deterministic verification or citations.",
        }

    def explain_evidence(
        self,
        question: str,
        evidence_passages: List[Dict[str, Any]],
        matter_label: str,
        timeout_s: float = 18.0,
    ) -> Dict[str, Any]:
        st = self.status()
        if not st["configured"]:
            return {
                "status": "unavailable",
                "groq_status": st,
                "explanation": None,
                "reason": "Paste GROQ_API_KEY into .env to activate optional Groq explanations (auto-reloads with no restart).",
            }

        if not evidence_passages:
            return {
                "status": "abstained",
                "groq_status": st,
                "explanation": "Abstained — no authorized evidence passages are available to explain.",
                "citations_used": [],
            }

        api_key = get_live_setting("GROQ_API_KEY", "")
        base_url = get_live_setting("GROQ_BASE_URL", "https://api.groq.com/openai/v1/chat/completions")
        model = st["model"]

        context_blocks = []
        allowed_ids = []
        for idx, ev in enumerate(evidence_passages[:6], start=1):
            sid = str(ev.get("source_id") or f"REF_{idx}")
            allowed_ids.append(sid)
            snippet = str(ev.get("passage") or "")[:900]
            context_blocks.append(f"[{sid}] ({ev.get('title') or ev.get('document_id') or 'source'}): {snippet}")

        system_prompt = (
            "You are VAIDH's evidence-constrained legal research assistant. "
            "Use ONLY the provided authorized source passages below. "
            "Cite exact [source_id] brackets for every factual statement. "
            "Never invent case holdings, citations, dates, amounts, or payment conclusions. "
            "Explicitly state uncertainty and missing information. "
            "Note that party assertions are not court findings."
        )
        user_prompt = (
            f"Matter scope: {matter_label}\n"
            f"Question: {question}\n\n"
            "Authorized Evidence Passages:\n" + "\n\n".join(context_blocks) + "\n\n"
            "Write a concise, grounded summary with exact [source_id] citations only."
        )

        body = {
            "model": model,
            "temperature": 0.1,
            "max_tokens": 1600,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            try:
                data = self._post_completion(api_key, base_url, body, timeout_s)
            except HTTPError as first_exc:
                err_text = first_exc.read().decode("utf-8", "ignore")
                if first_exc.code == 404 and "model_not_found" in err_text:
                    fallback_model = self._pick_available_chat_model(api_key, base_url)
                    if fallback_model and fallback_model != model:
                        model = fallback_model
                        body["model"] = fallback_model
                        data = self._post_completion(api_key, base_url, body, timeout_s)
                    else:
                        return {"status": "error", "groq_status": st, "explanation": None, "reason": f"Groq HTTP 404: {err_text[:240]}"}
                else:
                    return {"status": "error", "groq_status": st, "explanation": None, "reason": f"Groq HTTP {first_exc.code}: {err_text[:240]}"}
            choice0 = (data.get("choices") or [{}])[0]
            text = ((choice0.get("message") or {}).get("content") or "").strip()
            finish_reason = str(choice0.get("finish_reason") or "unknown")
            if not text:
                return {
                    "status": "error",
                    "groq_status": st,
                    "model": model,
                    "explanation": None,
                    "reason": (
                        f"Groq model '{model}' returned an empty answer (finish_reason={finish_reason}). "
                        "This can happen when a reasoning model uses its token budget on internal reasoning; please retry or shorten the question."
                    ),
                    "allowed_source_ids": allowed_ids,
                }
            return {
                "status": "ok",
                "groq_status": st,
                "model": model,
                "explanation": text,
                "finish_reason": finish_reason,
                "allowed_source_ids": allowed_ids,
            }
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", "ignore")[:240]
            return {"status": "error", "groq_status": st, "explanation": None, "reason": f"Groq HTTP {exc.code}: {detail}"}
        except (URLError, TimeoutError, ValueError, OSError) as exc:
            return {"status": "error", "groq_status": st, "explanation": None, "reason": f"Groq request failed: {exc}"}
