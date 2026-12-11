"""Keyless translation used only when the free assistant model is unreachable.

This keeps a short, data-driven English explanation useful for non-English
readers instead of discarding it. It is not used for normal replies.
"""

from __future__ import annotations

import logging

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)

# MyMemory expects region codes for some languages.
_TARGET_CODES = {"zh": "zh-CN"}


class Translator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.enabled = settings.translation_enabled
        self.url = settings.translation_url
        self.timeout = settings.translation_timeout_seconds

    def translate(self, text: str, target: str, source: str = "en") -> str | None:
        target_code = _TARGET_CODES.get(target, target)
        if not self.enabled or not text.strip() or target_code == source:
            return None

        try:
            response = httpx.get(
                self.url,
                params={"q": text[:480], "langpair": f"{source}|{target_code}"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            translated = (data.get("responseData") or {}).get("translatedText")
            if (
                isinstance(translated, str)
                and translated.strip()
                and "MYMEMORY WARNING" not in translated.upper()
            ):
                return translated.strip()
        except Exception as exc:  # noqa: BLE001 - public endpoint failures vary
            logger.warning("Translation fallback failed: %s", type(exc).__name__)
        return None
