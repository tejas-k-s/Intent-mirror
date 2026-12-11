"""Intent Capture chain: quick-pick options grounded in the readings."""

from __future__ import annotations

from typing import Any

from app.chains.base import StructuredChain
from app.prompts import intent_prompt
from app.schemas import IntentOption, IntentOptionSet, Interpretation

FALLBACK_LABELS: dict[str, str] = {
    "literal_permission": "I'm genuinely okay with whatever they decide.",
    "frustration_disengagement": "I'm frustrated but don't want to argue right now.",
    "passive_resignation": "I've disengaged for now, but the issue is not resolved.",
    "sincere_apology": "I'm genuinely sorry and want to repair the situation.",
    "apology_with_expectation": "I'm sorry, and I'd like us to talk about what happens next.",
    "limited_apology": "I'm apologizing to close the issue, not asking for anything more.",
    "timing_request": "I'm asking for this by a particular time.",
    "urgency_pressure": "I need this urgently and want them to prioritize it.",
    "unclear_scope": "I'm focused on timing, not on changing the scope.",
    "information_request": "I'm asking a genuine question and want an answer.",
    "indirect_request": "I'm hinting at a need rather than asking directly.",
    "challenge_or_skepticism": "I'm questioning the plan, not asking for reassurance.",
    "corrective_request": "I want a specific behavior or result changed.",
    "criticism_blame": "I'm upset about what happened and want them to know it.",
    "unclear_expectation": "I want the problem fixed, but the next step is not decided.",
    "literal_reading": "I mean what the message says literally.",
    "tone_uncertainty": "I'm not sure how the tone came across; I want to clarify it.",
    "tone_or_clarity_uncertainty": "I want the tone/meaning to be clear and not misread.",
    "context_dependent": "My meaning depends on the earlier conversation/context.",
    "question_intent_variation": "I'm asking directly, but there may be an underlying need behind the question.",
}


class IntentChain(StructuredChain[IntentOptionSet]):
    name = "intent_capture"
    schema = IntentOptionSet

    def build_prompt(self, payload: dict[str, Any]) -> tuple[str, str]:
        return intent_prompt(
            message=payload["message"],
            interpretations_json=payload["interpretations_json"],
        )

    def fallback(self, payload: dict[str, Any]) -> IntentOptionSet:
        readings: list[Interpretation] = payload["interpretations"]
        options: list[IntentOption] = []
        for index, reading in enumerate(readings[:5], start=1):
            label = FALLBACK_LABELS.get(
                reading.id,
                f"I mean the reading you called '{reading.label}'.",
            )
            options.append(
                IntentOption(
                    id=f"intent_{index}",
                    label=label,
                    description=reading.explanation,
                    interpretation_id=reading.id,
                )
            )
        return IntentOptionSet(
            question="What did you actually mean here? Pick the closest option or describe it yourself.",
            options=options,
        )
