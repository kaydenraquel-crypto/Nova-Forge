"""Optional LLM integration helpers for LangGraph."""

from __future__ import annotations

import logging
import os
from typing import Optional

logger = logging.getLogger("nova_forge.llm")


class LLMNotConfiguredError(RuntimeError):
    """Raised when LLM usage is requested but misconfigured."""


class LLMClient:
    """Simple wrapper for generating plans/audit notes via an LLM provider."""

    def __init__(self) -> None:
        self.provider = os.getenv("FORGE_LLM_PROVIDER", "")
        self.model = os.getenv("FORGE_LLM_MODEL", "")
        self.api_key = os.getenv("FORGE_LLM_API_KEY", "")
        self._client = None
        if self.provider and self.api_key:
            try:
                if self.provider.lower() == "openai":
                    import openai  # type: ignore

                    openai.api_key = self.api_key
                    self._client = openai
                elif self.provider.lower() == "litellm":
                    import litellm  # type: ignore

                    self._client = litellm
                else:
                    logger.warning("Unsupported LLM provider '%s'", self.provider)
            except Exception as exc:  # pragma: no cover - optional dependency
                logger.error("Failed to initialise LLM client: %s", exc)
                self._client = None

    @property
    def configured(self) -> bool:
        return self._client is not None

    def generate_plan(self, description: str, capabilities: list[str]) -> Optional[str]:
        """Return a short implementation plan or None when not configured."""
        if not self.configured:
            return None
        prompt = (
            "You are the planning brain for Nova Forge. Given the task description and capabilities, "
            "produce a concise three-step implementation plan.\n\n"
            f"Task: {description}\n"
            f"Capabilities: {', '.join(capabilities) if capabilities else 'generalist'}\n"
        )
        try:
            if self.provider.lower() == "openai":
                response = self._client.ChatCompletion.create(  # type: ignore[union-attr]
                    model=self.model or "gpt-4o-mini",
                    messages=[{"role": "system", "content": "You produce concise engineering plans."}, {"role": "user", "content": prompt}],
                    max_tokens=200,
                )
                return response["choices"][0]["message"]["content"].strip()  # type: ignore[index]
            if self.provider.lower() == "litellm":
                response = self._client.completion(  # type: ignore[union-attr]
                    model=self.model or "gpt-4o-mini",
                    messages=[{"role": "system", "content": "You produce concise engineering plans."}, {"role": "user", "content": prompt}],
                    max_tokens=200,
                )
                return response["choices"][0]["message"]["content"].strip()  # type: ignore[index]
        except Exception as exc:  # pragma: no cover
            logger.error("LLM plan generation failed: %s", exc)
        return None

    def generate_audit_notes(self, build_summary: str) -> Optional[str]:
        """Return audit notes or None when not configured."""
        if not self.configured:
            return None
        prompt = (
            "You are the auditing brain for Nova Forge. Summarise potential risks or follow-up items "
            "based on the build summary. Keep it to 3 bullet points.\n\n"
            f"Build Summary:\n{build_summary}\n"
        )
        try:
            if self.provider.lower() == "openai":
                response = self._client.ChatCompletion.create(  # type: ignore[union-attr]
                    model=self.model or "gpt-4o-mini",
                    messages=[{"role": "system", "content": "You produce concise engineering plans."}, {"role": "user", "content": prompt}],
                    max_tokens=150,
                )
                return response["choices"][0]["message"]["content"].strip()  # type: ignore[index]
            if self.provider.lower() == "litellm":
                response = self._client.completion(  # type: ignore[union-attr]
                    model=self.model or "gpt-4o-mini",
                    messages=[{"role": "system", "content": "You produce concise engineering plans."}, {"role": "user", "content": prompt}],
                    max_tokens=150,
                )
                return response["choices"][0]["message"]["content"].strip()  # type: ignore[index]
        except Exception as exc:  # pragma: no cover
            logger.error("LLM audit generation failed: %s", exc)
        return None


__all__ = ["LLMClient", "LLMNotConfiguredError"]
