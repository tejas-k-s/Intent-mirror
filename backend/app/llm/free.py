"""Free, keyless chat completion used by the Mirror assistant.

The endpoints here are best-effort: they need no account or API key, which keeps
the default setup usable. A configured provider is always preferred when one is
available. Only the reply text leaves this module; message content is never
logged.

LLM7 is the primary free endpoint because it answers quickly and tolerates
several requests in a row. Pollinations is kept as a fallback; its anonymous
tier allows roughly one request every 45 seconds, so it is not reliable as the
only provider.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Endpoint:
    name: str
    url: str
    model: str
    extra: dict[str, Any] = field(default_factory=dict)


def _endpoint_name(url: str) -> str:
    if "llm7.io" in url:
        return "llm7"
    if "pollinations" in url:
        return "pollinations"
    return "free"


def _models(value: str) -> list[str]:
    return [model.strip() for model in value.split(",") if model.strip()]


class FreeChatLLM:
    """Minimal OpenAI-compatible client for free, keyless endpoints."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.enabled = settings.free_assistant_enabled
        self.timeout = settings.free_assistant_timeout_seconds
        self.endpoints = self._build_endpoints(settings)
        self.last_provider: str | None = None

    @staticmethod
    def _build_endpoints(settings: Settings) -> tuple[_Endpoint, ...]:
        endpoints: list[_Endpoint] = []
        if settings.free_assistant_url:
            name = _endpoint_name(settings.free_assistant_url)
            for model in _models(settings.free_assistant_model):
                endpoints.append(_Endpoint(name, settings.free_assistant_url, model))
        if settings.free_assistant_fallback_url:
            name = _endpoint_name(settings.free_assistant_fallback_url)
            extra = {"private": True} if name == "pollinations" else {}
            for model in _models(settings.free_assistant_fallback_model):
                endpoints.append(
                    _Endpoint(
                        name,
                        settings.free_assistant_fallback_url,
                        model,
                        extra,
                    )
                )
        return tuple(endpoints)

    @property
    def provider_name(self) -> str:
        if self.last_provider:
            return self.last_provider
        return self.endpoints[0].name if self.endpoints else "free"

    def complete(self, system: str, human: str) -> str | None:
        """Return the model's raw text, or None when every endpoint fails."""
        self.last_provider = None
        if not self.enabled:
            return None

        for endpoint in self.endpoints:
            try:
                response = httpx.post(
                    endpoint.url,
                    json={
                        "model": endpoint.model,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": human},
                        ],
                        "temperature": self.settings.temperature,
                        **endpoint.extra,
                    },
                    timeout=self.timeout,
                )
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                if isinstance(content, str) and content.strip():
                    self.last_provider = endpoint.name
                    return content.strip()
            except Exception as exc:  # noqa: BLE001 - public endpoint failures vary
                logger.warning(
                    "Free assistant %s model %s failed: %s",
                    endpoint.name,
                    endpoint.model,
                    type(exc).__name__,
                )
        return None
