"""Minimal OpenAI-compatible LLM client.

Used for two things only: proposing draft rules from a document, and answering
grounded follow-up questions about a finished audit. It never makes a
compliance decision.
"""

from __future__ import annotations

import json
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self) -> None:
        self.base_url = (settings.llm_base_url or "").rstrip("/")
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model

    @property
    def available(self) -> bool:
        return bool(self.base_url and self.api_key)

    def complete(self, system: str, user: str, *, json_mode: bool = False) -> str | None:
        if not self.available:
            return None
        payload: dict = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=60,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except Exception:
            logger.exception("LLM call failed")
            return None

    def propose_rules(self, document_text: str) -> list[dict]:
        system = (
            "You extract compliance rules from documents. Return JSON only, as "
            '{"rules": [...]}. Each rule needs: code, category, requirement, '
            "source_document, source_page, severity, validation_method, params. "
            "Only include rules stated explicitly in the document. Never invent "
            "citations or requirements. If unsure, omit the rule."
        )
        content = self.complete(system, document_text[:12000], json_mode=True)
        if not content:
            return []
        try:
            parsed = json.loads(content)
            rules = parsed.get("rules", parsed) if isinstance(parsed, dict) else parsed
            return [r for r in rules if isinstance(r, dict) and r.get("code")]
        except Exception:
            logger.exception("Could not parse LLM rule proposal")
            return []


def get_llm() -> LLMClient:
    return LLMClient()
