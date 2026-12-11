import type {
  AmbiguityType,
  Likelihood,
  PersonaId,
  RewriteStyle,
  RiskLevel,
  ShiftType,
} from "./types";

export const styleMeta: Record<
  RewriteStyle,
  { label: string; description: string }
> = {
  direct: {
    label: "Direct",
    description: "Clear and plain. Says the thing without extra cushioning.",
  },
  warm: {
    label: "Warm",
    description: "Adds care and relationship signal, not new facts.",
  },
  formal: {
    label: "Formal",
    description: "Measured and professional, suited to written records.",
  },
};

export const likelihoodMeta: Record<
  Likelihood,
  { label: string; dot: string; chip: string; rank: number }
> = {
  high: {
    label: "High likelihood",
    dot: "bg-accent",
    chip: "bg-accent-soft text-accent-strong",
    rank: 3,
  },
  medium: {
    label: "Medium likelihood",
    dot: "bg-amber",
    chip: "bg-amber-soft text-amber",
    rank: 2,
  },
  low: {
    label: "Low likelihood",
    dot: "bg-line-strong",
    chip: "bg-surface-2 text-muted",
    rank: 1,
  },
};

export const riskMeta: Record<
  RiskLevel,
  { label: string; chip: string; bar: string }
> = {
  low: {
    label: "Low ambiguity risk",
    chip: "bg-mint-soft text-mint",
    bar: "bg-mint",
  },
  medium: {
    label: "Medium ambiguity risk",
    chip: "bg-amber-soft text-amber",
    bar: "bg-amber",
  },
  high: {
    label: "High ambiguity risk",
    chip: "bg-danger-soft text-danger",
    bar: "bg-danger",
  },
};

export const shiftMeta: Record<
  ShiftType,
  { label: string; tone: string }
> = {
  more_ambiguous: {
    label: "More ambiguous with context",
    tone: "bg-amber-soft text-amber",
  },
  less_ambiguous: {
    label: "Less ambiguous with context",
    tone: "bg-mint-soft text-mint",
  },
  meaning_changed: {
    label: "Context changes the meaning",
    tone: "bg-danger-soft text-danger",
  },
  no_material_change: {
    label: "No material change",
    tone: "bg-surface-2 text-muted",
  },
  cannot_determine: {
    label: "Cannot determine",
    tone: "bg-surface-2 text-muted",
  },
};

export const ambiguityLabels: Record<AmbiguityType, string> = {
  tone: "Tone",
  scope: "Scope",
  deadline: "Deadline",
  blame: "Blame",
  sarcasm: "Sarcasm",
  missing_referent: "Missing referent",
  cultural_idiom: "Cultural idiom",
  passive_aggression: "Passive aggression",
  over_brevity: "Over-brevity",
  none: "No dominant marker",
};

export const personaOptions: {
  id: PersonaId;
  label: string;
  description: string;
}[] = [
  {
    id: "manager",
    label: "Manager",
    description: "Reads for ownership, status, and follow-through.",
  },
  {
    id: "peer",
    label: "Peer",
    description: "Reads for collaboration and equal footing.",
  },
  {
    id: "customer",
    label: "Customer",
    description: "Reads for clarity, confidence, and next steps.",
  },
  {
    id: "anxious_reader",
    label: "Anxious reader",
    description: "Reads for hidden criticism or impending bad news.",
  },
  {
    id: "non_native_english",
    label: "Non-native English reader",
    description: "Reads idiom and shorthand more literally.",
  },
  {
    id: "different_cultural_style",
    label: "Different cultural style",
    description: "Reads directness and indirectness differently.",
  },
];

export const relationshipLabels: Record<string, string> = {
  manager: "Manager",
  peer: "Peer or colleague",
  customer: "Customer or client",
  partner: "Partner",
  friend: "Friend",
  family: "Family",
  unknown: "Not sure",
};

export const roleLabels: Record<string, string> = {
  recipient: "They wrote",
  sender: "I wrote",
  other: "Someone else",
};

export function providerLabel(provider: string): string {
  const normalized = provider.toLowerCase();
  if (normalized.includes("mock") || normalized.includes("heuristic")) {
    return "Local heuristic mode";
  }
  if (normalized.includes("llm7")) return "Free model (LLM7)";
  if (normalized.includes("pollinations") || normalized === "free") {
    return "Free model (Pollinations)";
  }
  if (normalized.includes("translation")) return "Translated fallback";
  if (normalized.includes("offline")) return "Offline explanation";
  if (normalized.includes("openai")) return "OpenAI";
  if (normalized.includes("anthropic")) return "Anthropic";
  if (normalized.includes("google")) return "Google";
  return provider;
}

export function countWords(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}

export function truncate(text: string, length = 110): string {
  if (text.length <= length) return text;
  return `${text.slice(0, length - 1).trimEnd()}…`;
}
