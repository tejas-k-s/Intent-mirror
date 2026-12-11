"""Meaning-preserving rewrite chain with a cautious offline fallback."""

from __future__ import annotations

from typing import Any

from app.chains.base import StructuredChain
from app.prompts import rewrite_prompt
from app.schemas import RewriteDraft, RewriteStyle


def _clean_intent(intent: str) -> str:
    value = " ".join(intent.strip().split())
    if not value:
        return "I want to be clear about my intent."
    value = value[0].upper() + value[1:]
    if value[-1] not in ".!?":
        value += "."
    return value


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text else text


def _has(text: str, markers: tuple[str, ...]) -> bool:
    return any(marker in text for marker in markers)


class RewriteChain(StructuredChain[RewriteDraft]):
    name = "rewrite_generator"
    schema = RewriteDraft

    def build_prompt(self, payload: dict[str, Any]) -> tuple[str, str]:
        return rewrite_prompt(
            message=payload["message"],
            context=payload["context"],
            relationship_type=payload["relationship_type"],
            confirmed_intent=payload["confirmed_intent"],
            style=payload["style"],
            feedback=payload.get("feedback"),
        )

    def fallback(self, payload: dict[str, Any]) -> RewriteDraft:
        message: str = payload["message"]
        intent: str = payload["confirmed_intent"]
        style: RewriteStyle = payload["style"]
        lowered_message = message.lower()
        lowered_intent = intent.lower()
        curt_permission = "fine" in lowered_message and _has(
            lowered_message, ("whatever", "do what you want", "do whatever", "up to you")
        )

        if curt_permission or _has(
            lowered_intent,
            ("okay with", "fine with", "comfortable with", "happy with", "give permission"),
        ):
            if _has(lowered_intent, ("frustrat", "annoy", "upset", "angry", "not argue", "don't argue")):
                revisit = _has(
                    lowered_intent,
                    ("revisit", "later", "talk", "discuss", "after", "cool off"),
                )
                return self._frustration(style, revisit)
            if _has(lowered_intent, ("resign", "given up", "give up", "stopped trying", "not resolved")):
                return self._resignation(style)
            if _has(lowered_intent, ("talk first", "discuss first", "before you decide", "before deciding")):
                return self._discuss_first(style)
            return self._literal_permission(style)

        if _has(lowered_intent, ("frustrat", "annoy", "upset", "angry")) and _has(
            lowered_message, ("fine", "whatever", "ok.", "okay.")
        ):
            return self._frustration(
                style,
                _has(lowered_intent, ("revisit", "later", "talk", "discuss")),
            )

        if "sorry" in lowered_intent or "apolog" in lowered_intent:
            return self._apology(style, intent)

        return self._intent_led(style, message, intent)

    @staticmethod
    def _literal_permission(style: RewriteStyle) -> RewriteDraft:
        texts = {
            "direct": "I'm okay with whatever you decide.",
            "warm": "I'm genuinely okay with whatever you decide.",
            "formal": "I am comfortable with whichever option you choose.",
        }
        return RewriteDraft(
            text=texts[style],
            what_changed=[
                "Replaced the curt fragments with an explicit statement of permission.",
                "Removed wording that could be read as frustration.",
            ],
            what_stayed_same=[
                "The recipient still has the decision.",
                "No new conditions or requests were added.",
            ],
        )

    @staticmethod
    def _frustration(style: RewriteStyle, revisit: bool) -> RewriteDraft:
        texts = {
            "direct": "I'm frustrated and I don't want to argue right now."
            + (" Can we revisit this later?" if revisit else ""),
            "warm": "I'm feeling frustrated, and I don't want to argue right now."
            + (" Could we talk about it later?" if revisit else ""),
            "formal": "I am frustrated and would prefer not to argue at this time."
            + (" May we revisit this later?" if revisit else ""),
        }
        changed = [
            "Named the frustration explicitly instead of relying on 'Fine' and 'whatever'.",
            "Removed the dismissive phrasing while keeping the same position.",
        ]
        if revisit:
            changed.append("Added the confirmed request to revisit the conversation later.")
        return RewriteDraft(
            text=texts[style],
            what_changed=changed,
            what_stayed_same=[
                "The sender does not want to continue the argument now.",
                "No new facts, blame, or commitments were added.",
            ],
        )

    @staticmethod
    def _resignation(style: RewriteStyle) -> RewriteDraft:
        texts = {
            "direct": "I've stopped pushing on this for now, but the issue isn't resolved.",
            "warm": "I'm stepping back from this for now, but I don't feel the issue is resolved.",
            "formal": "I am disengaging from this for now, but the matter remains unresolved.",
        }
        return RewriteDraft(
            text=texts[style],
            what_changed=["Made the withdrawal and the unresolved issue explicit."],
            what_stayed_same=[
                "The sender is stepping back for now.",
                "The sender does not consider the issue settled.",
            ],
        )

    @staticmethod
    def _discuss_first(style: RewriteStyle) -> RewriteDraft:
        texts = {
            "direct": "I'd like to talk about this before you decide.",
            "warm": "I'd like us to talk this through before you decide.",
            "formal": "I would like to discuss this before a decision is made.",
        }
        return RewriteDraft(
            text=texts[style],
            what_changed=["Replaced the open-ended permission with the confirmed request to talk first."],
            what_stayed_same=[
                "The sender is not refusing the decision outright.",
                "The sender wants a conversation before the decision is final.",
            ],
        )

    @staticmethod
    def _apology(style: RewriteStyle, intent: str) -> RewriteDraft:
        core = _clean_intent(intent)
        prefixes = {
            "direct": "",
            "warm": "I want to say this plainly: ",
            "formal": "To be clear: ",
        }
        return RewriteDraft(
            text=f"{prefixes[style]}{core}",
            what_changed=["Made the confirmed apology explicit and removed ambiguous framing."],
            what_stayed_same=[
                "The apology remains the core message.",
                "No new excuse, promise, or request was added.",
            ],
        )

    @staticmethod
    def _intent_led(style: RewriteStyle, message: str, intent: str) -> RewriteDraft:
        core = _clean_intent(intent)
        # Prefer expressing the confirmed intent clearly (do not blindly append original to avoid length/tone issues)
        if style == "direct":
            text = core
        elif style == "warm":
            # Soften gently without adding new emotions beyond what intent implies
            if core.lower().startswith("i "):
                text = f"I want to share clearly: {_lower_first(core)}"
            else:
                text = f"I want to share clearly: {core}"
        else:  # formal
            text = f"To clarify: {core}"
        return RewriteDraft(
            text=" ".join(text.split()),
            what_changed=[
                "Rephrased the message to clearly state the confirmed intent.",
                f"Adjusted wording for a {style} style.",
            ],
            what_stayed_same=[
                "The confirmed intent is preserved.",
                "No new facts, commitments, requests, or emotions were added beyond the confirmed intent.",
            ],
        )
