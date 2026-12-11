"""Strict Pydantic contracts shared by the API, chains, and evaluation scripts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

RiskLevel = Literal["low", "medium", "high"]
Likelihood = Literal["low", "medium", "high"]
RewriteStyle = Literal["direct", "warm", "formal"]
ContextRole = Literal["sender", "recipient", "other"]
RelationshipType = Literal["manager", "peer", "customer", "partner", "friend", "family", "unknown"]
PersonaId = Literal[
    "manager",
    "peer",
    "customer",
    "anxious_reader",
    "non_native_english",
    "different_cultural_style",
]
AmbiguityType = Literal[
    "tone",
    "scope",
    "deadline",
    "blame",
    "sarcasm",
    "missing_referent",
    "cultural_idiom",
    "passive_aggression",
    "over_brevity",
    "none",
]
SafetyCategory = Literal[
    "harassment",
    "threat",
    "coercion",
    "manipulation",
    "self_harm",
    "other",
]
ShiftType = Literal[
    "more_ambiguous",
    "less_ambiguous",
    "meaning_changed",
    "no_material_change",
    "cannot_determine",
]
ClarificationTarget = Literal["sender", "recipient"]


class StrictModel(BaseModel):
    """Base model that rejects unknown fields. Useful for LLM structured output."""

    model_config = ConfigDict(extra="forbid")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:10]}"


class ContextMessage(StrictModel):
    id: str = Field(default_factory=lambda: new_id("ctx"), max_length=64)
    role: ContextRole = "recipient"
    content: str = Field(min_length=1, max_length=5_000)
    include: bool = True

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Context messages cannot be blank.")
        return value.strip()


class AnalyzeRequest(StrictModel):
    message: str = Field(min_length=1, max_length=5_000)
    context: list[ContextMessage] = Field(default_factory=list, max_length=30)
    relationship_type: RelationshipType = "unknown"
    redact_pii: bool = False
    force_analysis: bool = False
    include_context_comparison: bool = True

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Please enter a message to analyze.")
        return value.strip()


class RedactionReport(StrictModel):
    enabled: bool
    count: int = Field(ge=0)
    note: str


class SafetyAssessment(StrictModel):
    flagged: bool
    category: SafetyCategory | None = None
    message: str
    policy: str = (
        "IntentMirror does not optimize messages for harassment, threats, coercion, "
        "deception, or manipulation."
    )


class RiskAssessment(StrictModel):
    level: RiskLevel
    score: int = Field(ge=0, le=100)
    rationale: str = Field(min_length=1, max_length=600)
    should_analyze: bool
    triggers: list[str] = Field(default_factory=list, max_length=6)


class AmbiguityTag(StrictModel):
    type: AmbiguityType
    confidence: Likelihood
    explanation: str = Field(min_length=1, max_length=400)


class AmbiguityAssessment(StrictModel):
    primary_type: AmbiguityType
    summary: str = Field(min_length=1, max_length=600)
    confidence: Likelihood
    tags: list[AmbiguityTag] = Field(min_length=1, max_length=4)


class Interpretation(StrictModel):
    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=90)
    explanation: str = Field(min_length=1, max_length=900)
    likelihood: Likelihood
    evidence: list[str] = Field(min_length=1, max_length=6)
    reader_impact: str = Field(min_length=1, max_length=700)
    requires_context: bool


class InterpretationSet(StrictModel):
    interpretations: list[Interpretation] = Field(min_length=2, max_length=5)


class IntentOption(StrictModel):
    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=140)
    description: str = Field(default="", max_length=300)
    interpretation_id: str | None = Field(default=None, max_length=40)


class IntentOptionSet(StrictModel):
    question: str = Field(min_length=1, max_length=300)
    options: list[IntentOption] = Field(min_length=2, max_length=5)


class ClarificationQuestion(StrictModel):
    id: str = Field(min_length=1, max_length=40)
    target: ClarificationTarget
    question: str = Field(min_length=1, max_length=300)
    why: str = Field(min_length=1, max_length=400)


class ClarificationSet(StrictModel):
    questions: list[ClarificationQuestion] = Field(min_length=1, max_length=2)


class ContextComparison(StrictModel):
    without_context_summary: str = Field(min_length=1, max_length=600)
    with_context_summary: str = Field(min_length=1, max_length=600)
    delta: str = Field(min_length=1, max_length=700)
    driving_message_ids: list[str] = Field(default_factory=list, max_length=6)
    shift: ShiftType
    confidence: Likelihood
    caveat: str = (
        "This comparison is a simulation based on visible text only. It cannot establish "
        "the sender's private intent or the recipient's actual reaction."
    )


class AnalysisMeta(StrictModel):
    provider: str
    analysis_skipped: bool
    phase: str = "phase-1"
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    disclaimer: str = (
        "Interpretations are plausible readings, not facts about what the sender means "
        "or how a real reader will respond."
    )


class AnalyzeResponse(StrictModel):
    request_id: str
    message_used: str
    context_used: list[ContextMessage]
    pii: RedactionReport
    safety: SafetyAssessment
    risk: RiskAssessment
    ambiguity: AmbiguityAssessment | None = None
    interpretations: list[Interpretation] = Field(default_factory=list)
    intent_options: list[IntentOption] = Field(default_factory=list)
    clarification_questions: list[ClarificationQuestion] = Field(default_factory=list)
    context_comparison: ContextComparison | None = None
    meta: AnalysisMeta


class SimulationRequest(StrictModel):
    message: str = Field(min_length=1, max_length=5_000)
    context: list[ContextMessage] = Field(default_factory=list, max_length=30)
    relationship_type: RelationshipType = "unknown"
    personas: list[PersonaId] = Field(min_length=1, max_length=6)
    confirmed_intent: str | None = Field(default=None, max_length=500)
    redact_pii: bool = False

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Please enter a message to simulate.")
        return value.strip()


class PersonaSimulationDraft(StrictModel):
    likely_reading: str = Field(min_length=1, max_length=700)
    emotional_effect: str = Field(min_length=1, max_length=500)
    confidence: Likelihood
    evidence: list[str] = Field(min_length=1, max_length=5)
    what_could_help: str = Field(min_length=1, max_length=500)
    caveat: str = Field(
        default=(
            "This is a simulated reading from one persona, not a fact about any real person."
        ),
        max_length=300,
    )


class PersonaSimulation(StrictModel):
    persona_id: PersonaId
    persona_label: str
    likely_reading: str
    emotional_effect: str
    confidence: Likelihood
    evidence: list[str]
    what_could_help: str
    caveat: str


class SimulationMeta(StrictModel):
    provider: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    simulation_notice: str = (
        "Reader simulations are illustrative hypotheses. They are not measurements of a "
        "real person's reaction and must not be treated as facts."
    )


class SimulationResponse(StrictModel):
    request_id: str
    message_used: str
    pii: RedactionReport
    safety: SafetyAssessment
    simulations: list[PersonaSimulation] = Field(default_factory=list)
    meta: SimulationMeta


class RewriteRequest(StrictModel):
    message: str = Field(min_length=1, max_length=5_000)
    context: list[ContextMessage] = Field(default_factory=list, max_length=30)
    relationship_type: RelationshipType = "unknown"
    confirmed_intent: str = Field(min_length=3, max_length=500)
    styles: list[RewriteStyle] = Field(
        default_factory=lambda: ["direct", "warm", "formal"],
        min_length=1,
        max_length=3,
    )
    redact_pii: bool = False

    @field_validator("message", "confirmed_intent")
    @classmethod
    def rewrite_fields_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value.strip()

    @field_validator("styles")
    @classmethod
    def styles_must_be_unique(cls, value: list[RewriteStyle]) -> list[RewriteStyle]:
        return list(dict.fromkeys(value))


class RewriteDraft(StrictModel):
    text: str = Field(min_length=1, max_length=5_000)
    what_changed: list[str] = Field(min_length=1, max_length=5)
    what_stayed_same: list[str] = Field(min_length=1, max_length=5)


class Verification(StrictModel):
    passed: bool
    intent_match: bool
    added_claims: bool
    added_commitments: bool
    added_emotions: bool
    added_requests: bool = False
    tone_drift: bool
    reasons: list[str] = Field(default_factory=list, max_length=8)
    confidence: Likelihood
    method: Literal["llm", "heuristic", "safety"]


class RewriteVerificationDraft(StrictModel):
    intent_match: bool
    added_claims: bool
    added_commitments: bool
    added_emotions: bool
    added_requests: bool = False
    tone_drift: bool
    reasons: list[str] = Field(default_factory=list, max_length=8)
    confidence: Likelihood


class DiffToken(StrictModel):
    text: str
    changed: bool


class RewriteDiff(StrictModel):
    before: list[DiffToken]
    after: list[DiffToken]


class RewriteResult(StrictModel):
    id: str
    style: RewriteStyle
    text: str
    diff: RewriteDiff
    what_changed: list[str]
    what_stayed_same: list[str]
    verification: Verification
    attempts: int = Field(ge=1)


class RewriteMeta(StrictModel):
    provider: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    disclaimer: str = (
        "A rewrite is not verified unless the independent verifier confirms that it matches "
        "your stated intent and adds no new claims, commitments, requests, or emotions."
    )


class RewriteResponse(StrictModel):
    request_id: str
    message_used: str
    pii: RedactionReport
    safety: SafetyAssessment
    rewrites: list[RewriteResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    meta: RewriteMeta


class VerifyRequest(StrictModel):
    message: str = Field(min_length=1, max_length=5_000)
    rewrite: str = Field(min_length=1, max_length=5_000)
    confirmed_intent: str = Field(min_length=3, max_length=500)
    style: RewriteStyle = "direct"


class VerifyResponse(StrictModel):
    verification: Verification
    provider: str


class ChatTurn(StrictModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4_000)


class ChatContext(StrictModel):
    """A compact snapshot of the workspace, built by the frontend.

    Only what the user can already see in the UI is shared with the assistant.
    """

    draft: str | None = Field(default=None, max_length=5_000)
    relationship_type: RelationshipType = "unknown"
    safety_flagged: bool = False
    risk_level: RiskLevel | None = None
    risk_rationale: str | None = Field(default=None, max_length=600)
    ambiguity_summary: str | None = Field(default=None, max_length=600)
    interpretations: list[str] = Field(default_factory=list, max_length=5)
    confirmed_intent: str | None = Field(default=None, max_length=500)


class ChatRequest(StrictModel):
    messages: list[ChatTurn] = Field(min_length=1, max_length=20)
    # "auto" and null both mean "match the language of the latest user message".
    language: str | None = Field(default=None, max_length=24)
    context: ChatContext | None = None

    @field_validator("messages")
    @classmethod
    def conversation_must_end_with_user(cls, value: list[ChatTurn]) -> list[ChatTurn]:
        if value[-1].role != "user":
            raise ValueError("The last chat turn must come from the user.")
        return value


class ChatReplyDraft(StrictModel):
    reply: str = Field(min_length=1, max_length=2_000)
    language: str = Field(default="en", min_length=2, max_length=40)
    suggestions: list[str] = Field(default_factory=list, max_length=3)


class ChatResponse(StrictModel):
    request_id: str
    reply: str
    language: str
    language_name: str
    suggestions: list[str] = Field(default_factory=list, max_length=3)
    grounded: bool
    provider: str
    disclaimer: str = (
        "Mirror explains the tool and the current analysis. It is not a counselor, "
        "lie detector, or prediction of how a real person will react."
    )
