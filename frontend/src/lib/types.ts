export type RiskLevel = "low" | "medium" | "high";
export type Likelihood = "low" | "medium" | "high";
export type RewriteStyle = "direct" | "warm" | "formal";
export type ContextRole = "sender" | "recipient" | "other";
export type RelationshipType =
  | "manager"
  | "peer"
  | "customer"
  | "partner"
  | "friend"
  | "family"
  | "unknown";
export type PersonaId =
  | "manager"
  | "peer"
  | "customer"
  | "anxious_reader"
  | "non_native_english"
  | "different_cultural_style";
export type AmbiguityType =
  | "tone"
  | "scope"
  | "deadline"
  | "blame"
  | "sarcasm"
  | "missing_referent"
  | "cultural_idiom"
  | "passive_aggression"
  | "over_brevity"
  | "none";
export type ShiftType =
  | "more_ambiguous"
  | "less_ambiguous"
  | "meaning_changed"
  | "no_material_change"
  | "cannot_determine";
export type SafetyCategory =
  | "harassment"
  | "threat"
  | "coercion"
  | "manipulation"
  | "self_harm"
  | "other";

export interface ContextMessage {
  id: string;
  role: ContextRole;
  content: string;
  include: boolean;
}

export interface RedactionReport {
  enabled: boolean;
  count: number;
  note: string;
}

export interface SafetyAssessment {
  flagged: boolean;
  category: SafetyCategory | null;
  message: string;
  policy: string;
}

export interface RiskAssessment {
  level: RiskLevel;
  score: number;
  rationale: string;
  should_analyze: boolean;
  triggers: string[];
}

export interface AmbiguityTag {
  type: AmbiguityType;
  confidence: Likelihood;
  explanation: string;
}

export interface AmbiguityAssessment {
  primary_type: AmbiguityType;
  summary: string;
  confidence: Likelihood;
  tags: AmbiguityTag[];
}

export interface Interpretation {
  id: string;
  label: string;
  explanation: string;
  likelihood: Likelihood;
  evidence: string[];
  reader_impact: string;
  requires_context: boolean;
}

export interface IntentOption {
  id: string;
  label: string;
  description: string;
  interpretation_id: string | null;
}

export interface ClarificationQuestion {
  id: string;
  target: "sender" | "recipient";
  question: string;
  why: string;
}

export interface ContextComparison {
  without_context_summary: string;
  with_context_summary: string;
  delta: string;
  driving_message_ids: string[];
  shift: ShiftType;
  confidence: Likelihood;
  caveat: string;
}

export interface AnalysisMeta {
  provider: string;
  analysis_skipped: boolean;
  phase: string;
  generated_at: string;
  disclaimer: string;
}

export interface AnalyzeResponse {
  request_id: string;
  message_used: string;
  context_used: ContextMessage[];
  pii: RedactionReport;
  safety: SafetyAssessment;
  risk: RiskAssessment;
  ambiguity: AmbiguityAssessment | null;
  interpretations: Interpretation[];
  intent_options: IntentOption[];
  clarification_questions: ClarificationQuestion[];
  context_comparison: ContextComparison | null;
  meta: AnalysisMeta;
}

export interface AnalyzeRequest {
  message: string;
  context: ContextMessage[];
  relationship_type: RelationshipType;
  redact_pii: boolean;
  force_analysis: boolean;
  include_context_comparison: boolean;
}

export interface PersonaSimulation {
  persona_id: PersonaId;
  persona_label: string;
  likely_reading: string;
  emotional_effect: string;
  confidence: Likelihood;
  evidence: string[];
  what_could_help: string;
  caveat: string;
}

export interface SimulationResponse {
  request_id: string;
  message_used: string;
  pii: RedactionReport;
  safety: SafetyAssessment;
  simulations: PersonaSimulation[];
  meta: {
    provider: string;
    generated_at: string;
    simulation_notice: string;
  };
}

export interface SimulationRequest {
  message: string;
  context: ContextMessage[];
  relationship_type: RelationshipType;
  personas: PersonaId[];
  confirmed_intent: string | null;
  redact_pii: boolean;
}

export interface Verification {
  passed: boolean;
  intent_match: boolean;
  added_claims: boolean;
  added_commitments: boolean;
  added_emotions: boolean;
  added_requests: boolean;
  tone_drift: boolean;
  reasons: string[];
  confidence: Likelihood;
  method: "llm" | "heuristic" | "safety";
}

export interface DiffToken {
  text: string;
  changed: boolean;
}

export interface RewriteResult {
  id: string;
  style: RewriteStyle;
  text: string;
  diff: {
    before: DiffToken[];
    after: DiffToken[];
  };
  what_changed: string[];
  what_stayed_same: string[];
  verification: Verification;
  attempts: number;
}

export interface RewriteResponse {
  request_id: string;
  message_used: string;
  pii: RedactionReport;
  safety: SafetyAssessment;
  rewrites: RewriteResult[];
  warnings: string[];
  meta: {
    provider: string;
    generated_at: string;
    disclaimer: string;
  };
}

export interface RewriteRequest {
  message: string;
  context: ContextMessage[];
  relationship_type: RelationshipType;
  confirmed_intent: string;
  styles: RewriteStyle[];
  redact_pii: boolean;
}

export interface HealthResponse {
  status: string;
  provider: string;
  phase: string;
  default_mode: string;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ChatContext {
  draft: string | null;
  relationship_type: RelationshipType;
  safety_flagged: boolean;
  risk_level: RiskLevel | null;
  risk_rationale: string | null;
  ambiguity_summary: string | null;
  interpretations: string[];
  confirmed_intent: string | null;
}

export interface ChatRequest {
  messages: ChatTurn[];
  language: string | null;
  context: ChatContext | null;
}

export interface ChatResponse {
  request_id: string;
  reply: string;
  language: string;
  language_name: string;
  suggestions: string[];
  grounded: boolean;
  provider: string;
  disclaimer: string;
}
