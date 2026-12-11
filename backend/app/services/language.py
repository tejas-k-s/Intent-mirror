"""Lightweight, dependency-free language detection for the assistant.

The detector is intentionally conservative: it recognises the scripts and the
stopwords used by the languages the local heuristic assistant can answer in.
Everything else falls back to English, and the caller can still override the
reply language explicitly.
"""

from __future__ import annotations

import re

# Languages the local heuristic assistant has full response templates for.
SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "hi", "mr", "es", "fr", "de", "pt", "it")

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "mr": "Marathi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "ur": "Urdu",
    "ar": "Arabic",
    "ru": "Russian",
    "uk": "Ukrainian",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "th": "Thai",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "nl": "Dutch",
    "tr": "Turkish",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "pl": "Polish",
}

_ALIASES: dict[str, str] = {
    "english": "en",
    "hindi": "hi",
    "हिन्दी": "hi",
    "हिंदी": "hi",
    "marathi": "mr",
    "मराठी": "mr",
    "spanish": "es",
    "español": "es",
    "espanol": "es",
    "french": "fr",
    "français": "fr",
    "francais": "fr",
    "german": "de",
    "deutsch": "de",
    "portuguese": "pt",
    "português": "pt",
    "portugues": "pt",
    "italian": "it",
    "italiano": "it",
    "bengali": "bn",
    "bangla": "bn",
    "tamil": "ta",
    "telugu": "te",
    "gujarati": "gu",
    "punjabi": "pa",
    "urdu": "ur",
    "arabic": "ar",
    "russian": "ru",
    "chinese": "zh",
    "mandarin": "zh",
    "japanese": "ja",
    "korean": "ko",
    "thai": "th",
    "dutch": "nl",
    "turkish": "tr",
    "indonesian": "id",
    "vietnamese": "vi",
    "polish": "pl",
}

# Script ranges are checked before stopwords. Devanagari is special-cased so
# Hindi and Marathi can be told apart.
_SCRIPTS: tuple[tuple[str, str], ...] = (
    ("bn", r"[\u0980-\u09FF]"),
    ("pa", r"[\u0A00-\u0A7F]"),
    ("gu", r"[\u0A80-\u0AFF]"),
    ("ta", r"[\u0B80-\u0BFF]"),
    ("te", r"[\u0C00-\u0C7F]"),
    ("kn", r"[\u0C80-\u0CFF]"),
    ("ml", r"[\u0D00-\u0D7F]"),
    ("th", r"[\u0E00-\u0E7F]"),
    ("ar", r"[\u0600-\u06FF]"),
    ("ru", r"[\u0400-\u04FF]"),
    ("ja", r"[\u3040-\u30FF]"),
    ("ko", r"[\uAC00-\uD7AF]"),
    ("zh", r"[\u4E00-\u9FFF]"),
)

_HINDI_MARKERS = (
    "है",
    "हैं",
    "और",
    "में",
    "नहीं",
    "क्या",
    "कैसे",
    "यह",
    "आप",
    "मुझे",
    "मेरा",
    "करें",
    "लगता",
    "संदेश",
    "जोखिम",
    "समझाएँ",
    "अनुवाद",
    "इरादा",
)

_MARATHI_MARKERS = (
    "आहे",
    "आहेत",
    "आणि",
    "मध्ये",
    "नाही",
    "काय",
    "कसे",
    "तुम्ही",
    "मला",
    "माझा",
    "माझी",
    "करा",
    "वाटते",
    "संदेश",
    "धोका",
    "समजावा",
    "भाषांतर",
    "हेतू",
)

_LATIN_STOPWORDS: dict[str, frozenset[str]] = {
    "en": frozenset(
        {
            "the", "and", "you", "your", "what", "how", "why", "this", "that", "is",
            "are", "was", "were", "can", "could", "does", "do", "mean", "explain",
            "about", "message", "risk", "should", "would", "will", "not", "with",
            "for", "from", "have", "here", "there",
        }
    ),
    "es": frozenset(
        {
            "el", "la", "los", "las", "un", "una", "que", "qué", "como", "cómo",
            "por", "para", "es", "son", "está", "este", "esta", "esto", "con",
            "del", "se", "su", "sus", "riesgo", "explica", "mensaje", "pero",
            "también", "muy", "quiero", "puedo",
        }
    ),
    "fr": frozenset(
        {
            "le", "la", "les", "un", "une", "des", "du", "que", "qui", "comment",
            "pour", "est", "sont", "ce", "cette", "avec", "pas", "plus", "risque",
            "explique", "message", "veux", "être", "mais", "vous", "nous", "dans",
        }
    ),
    "de": frozenset(
        {
            "der", "die", "das", "und", "was", "wie", "ist", "sind", "nicht", "ein",
            "eine", "mit", "für", "auf", "dass", "sich", "ich", "du", "risiko",
            "erkläre", "nachricht", "aber", "auch", "kann", "werden",
        }
    ),
    "pt": frozenset(
        {
            "o", "a", "os", "as", "um", "uma", "que", "como", "para", "é", "são",
            "está", "este", "esta", "com", "não", "mais", "risco", "explique",
            "mensagem", "isso", "você", "muito", "posso",
        }
    ),
    "it": frozenset(
        {
            "il", "lo", "la", "i", "gli", "le", "un", "una", "che", "come", "per",
            "è", "sono", "questo", "questa", "con", "non", "più", "rischio",
            "spiega", "messaggio", "anche", "perché", "posso",
        }
    ),
}

_WORD_RE = re.compile(r"[a-zA-ZÀ-ÿ]+")


def normalize_language(value: str | None) -> str | None:
    """Turn a language code, name, or locale into a bare ISO 639-1 code."""
    if not value:
        return None
    candidate = value.strip().lower().replace("_", "-")
    if not candidate or candidate in {"auto", "detect", "automatic"}:
        return None
    if candidate in _ALIASES:
        return _ALIASES[candidate]
    if candidate in LANGUAGE_NAMES:
        return candidate
    base = candidate.split("-")[0]
    if base in _ALIASES:
        return _ALIASES[base]
    if base in LANGUAGE_NAMES:
        return base
    return None


def language_name(code: str) -> str:
    return LANGUAGE_NAMES.get(code, code.upper())


def is_supported(code: str) -> bool:
    return code in SUPPORTED_LANGUAGES


def detect_language(text: str) -> str:
    """Return the most likely language code for `text`, defaulting to English."""
    if not text or not text.strip():
        return "en"

    devanagari = len(re.findall(r"[\u0900-\u097F]", text))
    if devanagari:
        return _devanagari_language(text)

    for code, pattern in _SCRIPTS:
        if re.search(pattern, text):
            return code

    return _latin_language(text)


def _devanagari_language(text: str) -> str:
    hindi = sum(text.count(marker) for marker in _HINDI_MARKERS)
    marathi = sum(text.count(marker) for marker in _MARATHI_MARKERS)
    return "mr" if marathi > hindi else "hi"


def _latin_language(text: str) -> str:
    words = [word.lower() for word in _WORD_RE.findall(text)]
    if not words:
        return "en"

    scores = {
        code: sum(1 for word in words if word in stopwords)
        for code, stopwords in _LATIN_STOPWORDS.items()
    }

    lowered = text.lower()
    if "¿" in text or "¡" in text:
        scores["es"] += 3
    if "ñ" in lowered:
        scores["es"] += 2
    if "ã" in lowered or "õ" in lowered:
        scores["pt"] += 2
    if "ß" in lowered:
        scores["de"] += 2
    if "ç" in lowered:
        scores["fr"] += 1
        scores["pt"] += 1

    best_code = "en"
    best_score = 0
    for code in ("en", "es", "fr", "de", "pt", "it"):
        score = scores.get(code, 0)
        if score > best_score:
            best_code = code
            best_score = score
    return best_code
