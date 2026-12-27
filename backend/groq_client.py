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
            "max_tokens": 450,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = Request(
            base_url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "VAIDH-Legal-Intelligence/1.0",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urlopen(req, timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = (((data.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
                return {
                    "status": "ok",
                    "groq_status": st,
                    "model": model,
                    "explanation": text.strip(),
                    "allowed_source_ids": allowed_ids,
                }
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", "ignore")[:240]
            return {"status": "error", "groq_status": st, "explanation": None, "reason": f"Groq HTTP {exc.code}: {detail}"}
        except (URLError, TimeoutError, ValueError, OSError) as exc:
            return {"status": "error", "groq_status": st, "explanation": None, "reason": f"Groq request failed: {exc}"}
