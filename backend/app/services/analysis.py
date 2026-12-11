"""Application services that orchestrate the chains.

The services contain no persistence. A request is processed in memory and the
response is returned; message content is never logged.
"""

from __future__ import annotations

import logging
from typing import Any

from app.chains.ambiguity import AmbiguityChain
from app.chains.assistant import (
    AssistantChain,
    AssistantRefusalChain,
    is_manipulation_request,
    parse_reply_draft,
)
from app.chains.clarification import ClarificationChain
from app.chains.comparison import ContextComparisonChain
from app.chains.intent import IntentChain
from app.chains.interpretations import (
    InterpretationChain,
    interpretations_as_json,
)
from app.chains.rewrite import RewriteChain
from app.chains.risk import RiskTriageChain
from app.chains.simulator import PERSONA_LABELS, SimulatorChain
from app.chains.verifier import VerifierChain
from app.config import Settings
from app.llm.free import FreeChatLLM
from app.llm.wrapper import create_llm
from app.schemas import (
    AnalysisMeta,
    AnalyzeRequest,
    AnalyzeResponse,
    ChatReplyDraft,
    ChatRequest,
    ChatResponse,
    ClarificationQuestion,
    ContextMessage,
    PersonaSimulation,
    RedactionReport,
    RewriteMeta,
    RewriteRequest,
    RewriteResponse,
    RewriteResult,
    RiskAssessment,
    SimulationMeta,
    SimulationRequest,
    SimulationResponse,
    Verification,
    VerifyRequest,
    VerifyResponse,
    new_id,
)
from app.services.language import detect_language, language_name, normalize_language
from app.services.redaction import redact_context, redact_text, redaction_note
from app.services.safety import assess_safety
from app.services.text import build_diff
from app.services.translation import Translator

logger = logging.getLogger(__name__)


def _redact_messages(
    messages: list[ContextMessage],
    enabled: bool,
) -> tuple[list[ContextMessage], int]:
    if not enabled:
        return messages, 0
    return redact_context(messages)


def _pii_report(enabled: bool, count: int) -> RedactionReport:
    return RedactionReport(
        enabled=enabled,
        count=count,
        note=redaction_note(enabled, count),
    )


class AnalysisService:
    """Runs the interpretation pipeline with a risk gate."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.llm = create_llm(settings)
        fallback = settings.allow_heuristic_fallback
        self.risk_chain = RiskTriageChain(self.llm, fallback)
        self.ambiguity_chain = AmbiguityChain(self.llm, fallback)
        self.interpretation_chain = InterpretationChain(self.llm, fallback)
        self.intent_chain = IntentChain(self.llm, fallback)
        self.clarification_chain = ClarificationChain(self.llm, fallback)
        self.comparison_chain = ContextComparisonChain(self.llm, fallback)

    @property
    def provider_name(self) -> str:
        return getattr(self.llm, "provider_name", "heuristic") if self.llm else "heuristic"

    def analyze(self, request: AnalyzeRequest) -> AnalyzeResponse:
        request_id = new_id("req")
        safety = assess_safety(request.message)

        context, context_redactions = _redact_messages(request.context, request.redact_pii)
        message, message_redactions = (
            redact_text(request.message) if request.redact_pii else (request.message, 0)
        )
        pii = _pii_report(request.redact_pii, context_redactions + message_redactions)

        if safety.flagged:
            return AnalyzeResponse(
                request_id=request_id,
                message_used=message,
                context_used=context,
                pii=pii,
                safety=safety,
                risk=RiskAssessment(
                    level="high",
                    score=100,
                    rationale="The safety gate blocked analysis. The draft is not eligible for refinement.",
                    should_analyze=False,
                    triggers=["safety policy"],
                ),
                meta=AnalysisMeta(
                    provider=self.provider_name,
                    analysis_skipped=True,
                ),
            )

        included = [item for item in context if item.include]
        payload: dict[str, Any] = {
            "message": message,
            "context": included,
            "relationship_type": request.relationship_type,
        }
        risk = self.risk_chain.run(payload)

        if risk.level == "low" and not request.force_analysis:
            return AnalyzeResponse(
                request_id=request_id,
                message_used=message,
                context_used=context,
                pii=pii,
                safety=safety,
                risk=risk,
                meta=AnalysisMeta(
                    provider=self.provider_name,
                    analysis_skipped=True,
                ),
            )

        ambiguity = self.ambiguity_chain.run(payload)
        interpretation_set = self.interpretation_chain.run(payload)
        readings = interpretation_set.interpretations
        intent_set = self.intent_chain.run(
            {
                "message": message,
                "interpretations": readings,
                "interpretations_json": interpretations_as_json(readings),
            }
        )

        needs_clarification = any(reading.requires_context for reading in readings) and (
            not included or ambiguity.confidence == "low" or risk.level == "high"
        )
        clarifications: list[ClarificationQuestion] = []
        if needs_clarification:
            clarification_set = self.clarification_chain.run(
                {
                    "message": message,
                    "context": included,
                    "interpretations_json": interpretations_as_json(readings),
                }
            )
            clarifications = clarification_set.questions

        comparison = None
        if included and request.include_context_comparison:
            comparison = self.comparison_chain.run(
                {
                    "message": message,
                    "context": included,
                }
            )
            valid_ids = {item.id for item in included}
            comparison = comparison.model_copy(
                update={
                    "driving_message_ids": [
                        item_id
                        for item_id in comparison.driving_message_ids
                        if item_id in valid_ids
                    ]
                }
            )

        return AnalyzeResponse(
            request_id=request_id,
            message_used=message,
            context_used=context,
            pii=pii,
            safety=safety,
            risk=risk,
            ambiguity=ambiguity,
            interpretations=readings,
            intent_options=intent_set.options,
            clarification_questions=clarifications,
            context_comparison=comparison,
            meta=AnalysisMeta(
                provider=self.provider_name,
                analysis_skipped=False,
            ),
        )


class SimulationService:
    """Runs one simulated reader pass per selected persona."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.llm = create_llm(settings)
        self.chain = SimulatorChain(self.llm, settings.allow_heuristic_fallback)

    @property
    def provider_name(self) -> str:
        return getattr(self.llm, "provider_name", "heuristic") if self.llm else "heuristic"

    def simulate(self, request: SimulationRequest) -> SimulationResponse:
        request_id = new_id("req")
        safety = assess_safety(f"{request.message}\n{request.confirmed_intent or ''}")
        context, context_redactions = _redact_messages(request.context, request.redact_pii)
        message, message_redactions = (
            redact_text(request.message) if request.redact_pii else (request.message, 0)
        )
        pii = _pii_report(request.redact_pii, context_redactions + message_redactions)

        if safety.flagged:
            return SimulationResponse(
                request_id=request_id,
                message_used=message,
                pii=pii,
                safety=safety,
                meta=SimulationMeta(provider=self.provider_name),
            )

        included = [item for item in context if item.include]
        simulations: list[PersonaSimulation] = []
        for persona_id in list(dict.fromkeys(request.personas))[: self.settings.max_simulated_personas]:
            draft = self.chain.run(
                {
                    "message": message,
                    "context": included,
                    "relationship_type": request.relationship_type,
                    "persona_id": persona_id,
                    "confirmed_intent": request.confirmed_intent,
                }
            )
            simulations.append(
                PersonaSimulation(
                    persona_id=persona_id,
                    persona_label=PERSONA_LABELS[persona_id],
                    likely_reading=draft.likely_reading,
                    emotional_effect=draft.emotional_effect,
                    confidence=draft.confidence,
                    evidence=draft.evidence,
                    what_could_help=draft.what_could_help,
                    caveat=draft.caveat,
                )
            )

        return SimulationResponse(
            request_id=request_id,
            message_used=message,
            pii=pii,
            safety=safety,
            simulations=simulations,
            meta=SimulationMeta(provider=self.provider_name),
        )


class RewriteService:
    """Generates style variants and gates each one through the verifier."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.llm = create_llm(settings)
        fallback = settings.allow_heuristic_fallback
        self.rewrite_chain = RewriteChain(self.llm, fallback)
        self.verifier_chain = VerifierChain(self.llm, fallback)

    @property
    def provider_name(self) -> str:
        return getattr(self.llm, "provider_name", "heuristic") if self.llm else "heuristic"

    def rewrite(self, request: RewriteRequest) -> RewriteResponse:
        request_id = new_id("req")
        safety = assess_safety(f"{request.message}\n{request.confirmed_intent}")
        context, context_redactions = _redact_messages(request.context, request.redact_pii)
        message, message_redactions = (
            redact_text(request.message) if request.redact_pii else (request.message, 0)
        )
        pii = _pii_report(request.redact_pii, context_redactions + message_redactions)
        meta = RewriteMeta(provider=self.provider_name)

        if safety.flagged:
            return RewriteResponse(
                request_id=request_id,
                message_used=message,
                pii=pii,
                safety=safety,
                warnings=[safety.message],
                meta=meta,
            )

        included = [item for item in context if item.include]
        results: list[RewriteResult] = []
        warnings: list[str] = []
        attempts_allowed = max(1, self.settings.max_rewrite_attempts)

        for style in request.styles:
            draft = None
            verification = None
            attempts_used = 0
            feedback: list[str] = []

            for attempt in range(1, attempts_allowed + 1):
                attempts_used = attempt
                draft = self.rewrite_chain.run(
                    {
                        "message": message,
                        "context": included,
                        "relationship_type": request.relationship_type,
                        "confirmed_intent": request.confirmed_intent,
                        "style": style,
                        "feedback": feedback,
                    }
                )
                output_safety = assess_safety(draft.text)
                if output_safety.flagged:
                    draft = None
                    warnings.append(
                        "A generated rewrite was withheld because it triggered the safety gate."
                    )
                    break

                verification = self.verifier_chain.verify(
                    {
                        "message": message,
                        "rewrite": draft.text,
                        "confirmed_intent": request.confirmed_intent,
                        "style": style,
                    }
                )
                if verification.passed:
                    break
                feedback = verification.reasons

            if draft is None or verification is None:
                continue

            results.append(
                RewriteResult(
                    id=new_id("rw"),
                    style=style,
                    text=draft.text,
                    diff=build_diff(message, draft.text),
                    what_changed=draft.what_changed,
                    what_stayed_same=draft.what_stayed_same,
                    verification=verification,
                    attempts=attempts_used,
                )
            )

        if not results and not warnings:
            warnings.append("No rewrite could be produced for the selected styles.")

        return RewriteResponse(
            request_id=request_id,
            message_used=message,
            pii=pii,
            safety=safety,
            rewrites=results,
            warnings=warnings,
            meta=meta,
        )


class VerifyService:
    """Standalone verifier endpoint for callers that already have a rewrite."""

    def __init__(self, settings: Settings) -> None:
        self.llm = create_llm(settings)
        self.chain = VerifierChain(self.llm, settings.allow_heuristic_fallback)

    @property
    def provider_name(self) -> str:
        return getattr(self.llm, "provider_name", "heuristic") if self.llm else "heuristic"

    def verify(self, request: VerifyRequest) -> VerifyResponse:
        safety = assess_safety(f"{request.message}\n{request.rewrite}\n{request.confirmed_intent}")
        if safety.flagged:
            verification = Verification(
                passed=False,
                intent_match=False,
                added_claims=True,
                added_commitments=True,
                added_emotions=True,
                added_requests=True,
                tone_drift=True,
                reasons=[safety.message],
                confidence="high",
                method="safety",
            )
            return VerifyResponse(verification=verification, provider=self.provider_name)

        verification = self.chain.verify(
            {
                "message": request.message,
                "rewrite": request.rewrite,
                "confirmed_intent": request.confirmed_intent,
                "style": request.style,
            }
        )
        return VerifyResponse(verification=verification, provider=self.provider_name)


class AssistantService:
    """Explains the app and the current workspace in the user's language.

    Replies are generated by the configured provider when one exists, otherwise
    by a free keyless model. No reply templates are used. If the model cannot be
    reached, the service composes a short explanation from the visible workspace
    and translates it for the reader.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.llm = create_llm(settings)
        self.chain = AssistantChain(self.llm, fallback_enabled=False)
        self.refusal_chain = AssistantRefusalChain(self.llm, fallback_enabled=False)
        self.free = FreeChatLLM(settings)
        self.translator = Translator(settings)

    @property
    def provider_name(self) -> str:
        if self.llm is not None:
            return getattr(self.llm, "provider_name", "unknown")
        if self.free.enabled:
            return self.free.provider_name
        return "offline"

    def chat(self, request: ChatRequest) -> ChatResponse:
        request_id = new_id("req")
        turns = request.messages[-12:]
        latest = next(turn.content for turn in reversed(turns) if turn.role == "user")
        detected = detect_language(latest)
        requested = normalize_language(request.language)
        language = requested or detected

        transcript = "\n".join(f"{turn.role.upper()}: {turn.content}" for turn in turns)
        payload = {
            "transcript": transcript,
            "latest": latest,
            "language": language,
            "language_name": language_name(language),
            "context": request.context,
        }

        # Detection is deterministic; the refusal wording is generated in the
        # user's language so it is not a canned English response.
        unsafe = is_manipulation_request(latest)
        chain = self.refusal_chain if unsafe else self.chain
        draft, provider = self._generate(chain, payload, language, unsafe)

        context = request.context
        grounded = bool(
            context
            and (
                context.draft
                or context.interpretations
                or context.risk_level
                or context.confirmed_intent
                or context.safety_flagged
            )
        )
        return ChatResponse(
            request_id=request_id,
            reply=draft.reply,
            language=draft.language,
            language_name=language_name(draft.language),
            suggestions=draft.suggestions,
            grounded=grounded,
            provider=provider,
        )

    def _generate(
        self,
        chain: AssistantChain,
        payload: dict[str, Any],
        language: str,
        unsafe: bool,
    ) -> tuple[ChatReplyDraft, str]:
        system, human = chain.build_prompt(payload)

        if self.llm is not None:
            try:
                result = self.llm.structured(system, human, chain.schema)
                return chain.validate(result, payload), chain.provider_name
            except Exception as exc:  # noqa: BLE001 - provider errors vary
                logger.warning("Assistant provider failed: %s", type(exc).__name__)

        raw = self.free.complete(system, human)
        if raw:
            parsed = parse_reply_draft(raw, language)
            if parsed is not None:
                return parsed, self.free.provider_name

        english = self._offline_explanation(payload, unsafe)
        translated = self.translator.translate(english, language)
        if translated:
            return (
                ChatReplyDraft(reply=translated, language=language, suggestions=[]),
                "translation",
            )
        return (
            ChatReplyDraft(reply=english, language="en", suggestions=[]),
            "offline",
        )

    @staticmethod
    def _offline_explanation(payload: dict[str, Any], unsafe: bool) -> str:
        if unsafe:
            return (
                "I can't help with manipulation, coercion, threats, or wording meant to steer "
                "someone's feelings. I can help you state your intent clearly or examine how a "
                "message might be read."
            )

        context = payload.get("context")
        latest = str(payload.get("latest", "")).lower()
        parts: list[str] = []

        has_workspace = bool(
            context
            and (
                context.draft
                or context.interpretations
                or context.risk_level
                or context.confirmed_intent
                or context.safety_flagged
            )
        )
        if not has_workspace:
            parts.append(
                "There is no analysis yet. Paste a draft and run Analyze, and I can explain "
                "its risk, readings, and rewrite options."
            )
        else:
            if context.safety_flagged:
                parts.append(
                    "The current draft was blocked by the safety gate, so no readings or "
                    "rewrites were generated."
                )
            elif context.risk_level:
                parts.append(f"The current risk gate is {context.risk_level}.")
                if context.risk_rationale:
                    parts.append(context.risk_rationale)
            if context.interpretations:
                parts.append(
                    "Plausible readings: " + "; ".join(context.interpretations[:3]) + "."
                )
            if context.confirmed_intent:
                parts.append(f"Your confirmed intent is: {context.confirmed_intent}")

        if any(word in latest for word in ("privacy", "stored", "store", "save", "data")):
            parts.append(
                "IntentMirror stores nothing; the draft and chat stay in your browser."
            )
        if any(word in latest for word in ("rewrite", "rephrase", "style")):
            parts.append(
                "Rewrites come in direct, warm, and formal styles and are independently "
                "verified for added meaning."
            )
        if "risk" in latest and not (context and context.risk_level):
            parts.append(
                "The risk gate estimates how many materially different readings the wording "
                "allows."
            )
        return " ".join(parts)
