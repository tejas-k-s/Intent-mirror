"""Interpretation Generator chain with a conservative deterministic fallback."""

from __future__ import annotations

import json
import re
from typing import Any

from app.chains.base import StructuredChain
from app.prompts import interpretation_prompt
from app.schemas import (
    ContextMessage,
    Interpretation,
    InterpretationSet,
    Likelihood,
)
from app.services.text import split_sentences


def _exact_quote(text: str, needle: str | None = None) -> str:
    """Return an exact substring, never a fabricated or ellipsis-truncated quote."""
    if needle:
        for sentence in split_sentences(text):
            if needle.lower() in sentence.lower():
                return sentence.strip()
    if text.strip():
        stripped = text.strip()
        return stripped if len(stripped) <= 320 else stripped[:320]
    return "(empty)"


def _reading(
    identifier: str,
    label: str,
    explanation: str,
    likelihood: Likelihood,
    evidence: list[str],
    reader_impact: str,
    requires_context: bool,
) -> Interpretation:
    return Interpretation(
        id=identifier,
        label=label,
        explanation=explanation,
        likelihood=likelihood,
        evidence=evidence[:6],
        reader_impact=reader_impact,
        requires_context=requires_context,
    )


def _has(messages: list[ContextMessage], markers: tuple[str, ...]) -> bool:
    text = " ".join(item.content.lower() for item in messages if item.include)
    return any(marker in text for marker in markers)


class InterpretationChain(StructuredChain[InterpretationSet]):
    name = "interpretation_generator"
    schema = InterpretationSet

    def build_prompt(self, payload: dict[str, Any]) -> tuple[str, str]:
        return interpretation_prompt(
            message=payload["message"],
            context=payload["context"],
            relationship_type=payload["relationship_type"],
        )

    def validate(self, result: InterpretationSet, payload: dict[str, Any]) -> InterpretationSet:
        readings = result.interpretations
        if not 2 <= len(readings) <= 5:
            raise ValueError("An analysis must contain 2-5 interpretations.")
        if len({reading.id for reading in readings}) != len(readings):
            raise ValueError("Interpretation IDs must be unique.")
        if len({reading.label.lower() for reading in readings}) != len(readings):
            raise ValueError("Interpretation labels must be unique.")

        source = payload["message"] + "\n" + "\n".join(
            item.content for item in payload["context"] if item.include
        )
        normalized_source = " ".join(source.lower().split())
        for reading in readings:
            for quote in reading.evidence:
                normalized_quote = " ".join(quote.strip("\"'“”").lower().split())
                if normalized_quote and normalized_quote not in normalized_source:
                    raise ValueError("Evidence must be a verbatim quote from the source.")
        return result

    def fallback(self, payload: dict[str, Any]) -> InterpretationSet:
        message: str = payload["message"]
        context: list[ContextMessage] = payload["context"]
        included = [item for item in context if item.include]
        lowered = message.lower()
        word_count = len(re.findall(r"\b\w+\b", message))
        has_prior_tension = _has(
            included,
            ("but", "no", "disagree", "however", "again", "last time", "late", "failed", "wrong", "issue", "problem"),
        )
        first = _exact_quote(message)
        second = _exact_quote(message, "whatever") if "whatever" in lowered else None

        # Pattern-specific cases (keep existing good heuristics)
        if "fine" in lowered and any(
            marker in lowered for marker in ("whatever", "do what you want", "do whatever", "up to you")
        ):
            evidence = [first]
            if second and second != first:
                evidence.append(second)
            context_evidence = []
            if has_prior_tension and included:
                context_evidence.append(_exact_quote(included[-1].content))
            return InterpretationSet(
                interpretations=[
                    _reading(
                        "literal_permission",
                        "Literal permission",
                        "Read literally, the sender is giving the recipient permission to choose. "
                        "The words themselves do not require a hidden meaning.",
                        "high" if not has_prior_tension else "medium",
                        evidence,
                        "The recipient may take the message at face value and proceed with "
                        "their preferred option.",
                        False,
                    ),
                    _reading(
                        "frustration_disengagement",
                        "Frustration or disengagement",
                        "A one-word 'Fine' followed by 'whatever' is sometimes used when someone "
                        "is upset but does not want to continue the discussion. The text alone "
                        "cannot establish whether that is happening here.",
                        "medium",
                        evidence + context_evidence,
                        "Some readers may sense tension and feel unsure whether proceeding is "
                        "actually welcome.",
                        True,
                    ),
                    _reading(
                        "passive_resignation",
                        "Passive resignation after disagreement",
                        "The message could signal that the sender has stopped trying to influence "
                        "the decision. This is a plausible reading only if the prior conversation "
                        "contained disagreement; it is not a fact about the sender's feelings.",
                        "medium" if has_prior_tension else "low",
                        evidence + context_evidence,
                        "The recipient may feel the conversation is unresolved even though they "
                        "have been given the decision.",
                        True,
                    ),
                ]
            )

        if "sorry" in lowered or "apolog" in lowered:
            return InterpretationSet(
                interpretations=[
                    _reading(
                        "sincere_apology",
                        "Sincere apology",
                        "The message acknowledges a problem and may be intended as a genuine "
                        "apology. The visible words support that reading but cannot prove sincerity.",
                        "high" if word_count >= 8 else "medium",
                        [first],
                        "The recipient may experience repair or relief, or may wait to see whether "
                        "the apology is followed by a change in behavior.",
                        False,
                    ),
                    _reading(
                        "apology_with_expectation",
                        "Apology that expects a response",
                        "The apology may also imply that the sender wants reassurance, forgiveness, "
                        "or a specific next step. That expectation is not explicit.",
                        "medium",
                        [first],
                        "Some readers may feel pressure to respond quickly or to reassure the sender.",
                        True,
                    ),
                    _reading(
                        "limited_apology",
                        "Limited or procedural apology",
                        "Depending on the relationship and prior messages, the apology may be a "
                        "social ritual rather than an offer to repair the situation.",
                        "low" if not has_prior_tension else "medium",
                        [first],
                        "The recipient may accept the words while still feeling uncertain about "
                        "what will change.",
                        True,
                    ),
                ]
            )

        if any(marker in lowered for marker in ("asap", "deadline", "by eod", "end of day", "soon", "when you can", "urgent", "urgently")):
            return InterpretationSet(
                interpretations=[
                    _reading(
                        "timing_request",
                        "Request about timing",
                        "The message appears to communicate a time expectation or urgency. The exact deadline "
                        "or priority may need confirmation from the text/context.",
                        "medium",
                        [first],
                        "The recipient may act quickly or may ask for a clearer deadline depending on how urgent it feels.",
                        False,
                    ),
                    _reading(
                        "urgency_pressure",
                        "Urgency or pressure",
                        "Timing words can be read as pressure, especially if the recipient is busy or if there was prior tension.",
                        "medium" if has_prior_tension else "low",
                        [first],
                        "Some readers may feel rushed or defensive rather than simply informed.",
                        True,
                    ),
                    _reading(
                        "unclear_scope",
                        "Unclear scope or next step",
                        "The message may emphasize timing but not fully state what is needed or what 'done' means.",
                        "medium",
                        [first],
                        "The recipient may do the wrong amount of work or seek clarification.",
                        False,
                    ),
                ]
            )

        # General fallback (improved): works for any arbitrary text
        cues: list[str] = []
        if "?" in message:
            cues.append("contains a question")
        if "!" in message:
            cues.append("uses emphasis (exclamation)")
        if message.isupper() and word_count >= 3:
            cues.append("is in ALL CAPS (may feel intense)")
        if any(w in lowered for w in ("please", "pls", "could you", "can you", "would you")):
            cues.append("includes a polite request phrasing")
        if any(w in lowered for w in ("must", "need to", "have to", "required")):
            cues.append("uses strong obligation language")
        if any(w in lowered for w in ("maybe", "perhaps", "might", "not sure", "i think")):
            cues.append("includes hedging/uncertainty words")

        cue_text = (" Notable cues: " + ", ".join(cues) + ".") if cues else ""

        interpretations = [
            _reading(
                "literal_reading",
                "Straightforward reading",
                (
                    "The most direct reading is that the message says what it says: the sender is communicating the stated content. "
                    "No additional implied message is required to understand the words."
                    + cue_text
                ),
                "high" if word_count >= 6 and not has_prior_tension else "medium",
                [first],
                "Many readers will take this at face value and respond to the stated content.",
                False,
            ),
            _reading(
                "tone_or_clarity_uncertainty",
                "Tone or clarity may be uncertain",
                (
                    "Depending on reader expectations, the tone could be read as neutral, curt, warm, or tense. "
                    "Short or punctuation-heavy messages often leave tone ambiguous from text alone."
                    + cue_text
                ),
                "medium" if word_count <= 18 else "low",
                [first],
                "Some readers may infer a tone the sender did not intend, especially without shared context.",
                True,
            ),
            _reading(
                "context_dependent",
                "Meaning depends on context",
                (
                    "The full intent may depend on prior conversation, relationship history, timing, or what the recipient already knows. "
                    "This reading treats the message as part of an ongoing exchange rather than in isolation."
                ),
                "medium",
                [first] + ([_exact_quote(included[-1].content)] if included else []),
                "Readers may interpret this through recent messages or assumptions, which can shift what they think is meant.",
                True,
            ),
        ]

        # If it's a question, add a fourth reading
        if "?" in message:
            interpretations.append(
                _reading(
                    "question_intent_variation",
                    "Question may carry an implied request",
                    "The question could be a direct ask for information, or it could indirectly signal a need, concern, or request for action.",
                    "medium",
                    [first],
                    "Some readers answer only the literal question while missing a possible underlying ask.",
                    True,
                )
            )

        return InterpretationSet(interpretations=interpretations[:5])


def interpretations_as_json(readings: list[Interpretation]) -> str:
    return json.dumps([reading.model_dump() for reading in readings], ensure_ascii=False)
