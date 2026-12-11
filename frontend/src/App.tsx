import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./lib/api";
import type {
  AnalyzeResponse,
  ChatContext,
  ContextMessage,
  PersonaId,
  RelationshipType,
  RewriteResponse,
  SimulationResponse,
} from "./lib/types";
import { Header } from "./components/Header";
import { ChatWidget } from "./components/ChatWidget";
import { ComposerPanel } from "./components/ComposerPanel";
import { PrivacyCard } from "./components/PrivacyCard";
import { RiskCard } from "./components/RiskCard";
import { Tabs } from "./components/Tabs";
import type { TabDefinition } from "./components/Tabs";
import { InterpretationsPanel } from "./components/InterpretationsPanel";
import { ComparisonPanel } from "./components/ComparisonPanel";
import { SimulatorPanel } from "./components/SimulatorPanel";
import { RewritePanel } from "./components/RewritePanel";
import {
  AnalysisSkeleton,
  IdleState,
  LowRiskPanel,
  SafetyPanel,
  StaleBanner,
} from "./components/States";
import { MessageSquare, Split, Users, Wand } from "./components/Icons";

type TabKey = "interpretations" | "comparison" | "simulator" | "rewrite";

const EXAMPLE_DRAFT = "Fine. Do whatever you want.";

const EXAMPLE_CONTEXT: ContextMessage[] = [
  {
    id: "ctx_example_decision",
    role: "recipient",
    content:
      "Hey, can we push the launch review to Monday? I know we agreed on Friday, but the QA pass is taking longer than expected.",
    include: true,
  },
];

function newContextId(): string {
  const random =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 12)
      : Math.random().toString(36).slice(2, 14);
  return `ctx_${random}`;
}

function cleanContext(context: ContextMessage[]): ContextMessage[] {
  return context
    .filter((message) => message.content.trim().length > 0)
    .map((message) => ({ ...message, content: message.content.trim() }));
}

function buildSignature(
  draft: string,
  context: ContextMessage[],
  relationship: RelationshipType,
  redactPii: boolean,
): string {
  return JSON.stringify({
    draft: draft.trim(),
    context: cleanContext(context).map(({ role, content, include }) => ({
      role,
      content,
      include,
    })),
    relationship,
    redactPii,
  });
}

function messageOf(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

export default function App() {
  const [draft, setDraft] = useState("");
  const [context, setContext] = useState<ContextMessage[]>([]);
  const [relationship, setRelationship] = useState<RelationshipType>("unknown");
  const [redactPii, setRedactPii] = useState(false);

  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [lastSignature, setLastSignature] = useState<string | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [piiCount, setPiiCount] = useState(0);

  const [activeTab, setActiveTab] = useState<TabKey>("interpretations");

  const [simulation, setSimulation] = useState<SimulationResponse | null>(null);
  const [simulationLoading, setSimulationLoading] = useState(false);
  const [simulationError, setSimulationError] = useState<string | null>(null);

  const [confirmedIntent, setConfirmedIntent] = useState("");
  const [rewrites, setRewrites] = useState<RewriteResponse | null>(null);
  const [rewriteLoading, setRewriteLoading] = useState(false);
  const [rewriteError, setRewriteError] = useState<string | null>(null);

  const [provider, setProvider] = useState<string | null>(null);
  const [online, setOnline] = useState<boolean | null>(null);

  const inputVersion = useRef(0);
  const analysisToken = useRef(0);
  const simulationToken = useRef(0);
  const rewriteToken = useRef(0);
  const resultsRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .health()
      .then((health) => {
        if (cancelled) return;
        setProvider(health.provider);
        setOnline(true);
      })
      .catch(() => {
        if (cancelled) return;
        setOnline(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const currentSignature = useMemo(
    () => buildSignature(draft, context, relationship, redactPii),
    [draft, context, relationship, redactPii],
  );
  const isStale = Boolean(
    analysis && lastSignature && currentSignature !== lastSignature,
  );

  const chatContext: ChatContext = useMemo(
    () => ({
      draft: draft.trim() ? draft.trim() : null,
      relationship_type: relationship,
      safety_flagged: analysis?.safety.flagged ?? false,
      risk_level: analysis?.risk.level ?? null,
      risk_rationale: analysis?.risk.rationale ?? null,
      ambiguity_summary: analysis?.ambiguity?.summary ?? null,
      interpretations: (analysis?.interpretations ?? []).map(
        (reading) => `${reading.label} (${reading.likelihood} likelihood)`,
      ),
      confirmed_intent: confirmedIntent || null,
    }),
    [draft, relationship, analysis, confirmedIntent],
  );

  function invalidateGenerated() {
    inputVersion.current += 1;
    setSimulation(null);
    setSimulationError(null);
    setRewrites(null);
    setRewriteError(null);
    setConfirmedIntent("");
    setPiiCount(0);
  }

  function handleDraftChange(value: string) {
    setDraft(value);
    setAnalysisError(null);
    invalidateGenerated();
  }

  function handleContextChange(id: string, patch: Partial<ContextMessage>) {
    setContext((current) =>
      current.map((message) =>
        message.id === id ? { ...message, ...patch } : message,
      ),
    );
    setAnalysisError(null);
    invalidateGenerated();
  }

  function handleAddContext() {
    if (context.length >= 30) return;
    setContext((current) => [
      ...current,
      { id: newContextId(), role: "recipient", content: "", include: true },
    ]);
  }

  function handleRemoveContext(id: string) {
    setContext((current) => current.filter((message) => message.id !== id));
    setAnalysisError(null);
    invalidateGenerated();
  }

  function handleClearContext() {
    setContext([]);
    setAnalysisError(null);
    invalidateGenerated();
  }

  function handleRelationshipChange(value: RelationshipType) {
    setRelationship(value);
    setAnalysisError(null);
    invalidateGenerated();
  }

  function handleRedactChange(value: boolean) {
    setRedactPii(value);
    setAnalysisError(null);
    invalidateGenerated();
  }

  function cancelPendingRequests() {
    analysisToken.current += 1;
    setAnalysisLoading(false);
    simulationToken.current += 1;
    setSimulationLoading(false);
    rewriteToken.current += 1;
    setRewriteLoading(false);
  }

  function loadExample() {
    cancelPendingRequests();
    inputVersion.current += 1;
    setDraft(EXAMPLE_DRAFT);
    setContext(EXAMPLE_CONTEXT.map((message) => ({ ...message })));
    setRelationship("manager");
    setRedactPii(false);
    setAnalysis(null);
    setLastSignature(null);
    setAnalysisError(null);
    setPiiCount(0);
    setActiveTab("interpretations");
    setSimulation(null);
    setSimulationError(null);
    setRewrites(null);
    setRewriteError(null);
    setConfirmedIntent("");
    window.setTimeout(() => {
      document.getElementById("draft")?.focus();
    }, 0);
  }

  function clearEverything() {
    cancelPendingRequests();
    inputVersion.current += 1;
    setDraft("");
    setContext([]);
    setRelationship("unknown");
    setRedactPii(false);
    setAnalysis(null);
    setLastSignature(null);
    setAnalysisError(null);
    setPiiCount(0);
    setActiveTab("interpretations");
    setSimulation(null);
    setSimulationError(null);
    setRewrites(null);
    setRewriteError(null);
    setConfirmedIntent("");
    window.setTimeout(() => {
      document.getElementById("draft")?.focus();
    }, 0);
  }

  async function handleAnalyze(force = false) {
    if (!draft.trim()) return;

    const token = analysisToken.current + 1;
    analysisToken.current = token;
    const version = inputVersion.current;
    const clean = cleanContext(context);
    const signature = buildSignature(draft, context, relationship, redactPii);

    setAnalysisLoading(true);
    setAnalysisError(null);
    setAnalysis(null);
    setLastSignature(null);
    setPiiCount(0);
    setSimulation(null);
    setSimulationError(null);
    setRewrites(null);
    setRewriteError(null);
    setConfirmedIntent("");

    try {
      const response = await api.analyze({
        message: draft,
        context: clean,
        relationship_type: relationship,
        redact_pii: redactPii,
        force_analysis: force,
        include_context_comparison: true,
      });
      if (
        analysisToken.current !== token ||
        inputVersion.current !== version
      ) {
        return;
      }
      setAnalysis(response);
      setLastSignature(signature);
      setPiiCount(response.pii.count);
      if (!response.safety.flagged) {
        setActiveTab("interpretations");
      }
    } catch (error) {
      if (analysisToken.current !== token) return;
      setAnalysisError(messageOf(error));
    } finally {
      if (analysisToken.current === token) {
        setAnalysisLoading(false);
      }
    }
  }

  async function handleSimulate(personas: PersonaId[]) {
    if (!draft.trim() || personas.length === 0) return;

    const token = simulationToken.current + 1;
    simulationToken.current = token;
    const version = inputVersion.current;
    const clean = cleanContext(context);

    setSimulationLoading(true);
    setSimulationError(null);

    try {
      const response = await api.simulate({
        message: draft,
        context: clean,
        relationship_type: relationship,
        personas,
        confirmed_intent: confirmedIntent || null,
        redact_pii: redactPii,
      });
      if (
        simulationToken.current !== token ||
        inputVersion.current !== version
      ) {
        return;
      }
      setSimulation(response);
      setPiiCount(response.pii.count);
    } catch (error) {
      if (simulationToken.current !== token) return;
      setSimulationError(messageOf(error));
    } finally {
      if (simulationToken.current === token) {
        setSimulationLoading(false);
      }
    }
  }

  async function runRewrite(intent: string) {
    if (!draft.trim() || intent.trim().length < 3) return;

    const token = rewriteToken.current + 1;
    rewriteToken.current = token;
    const version = inputVersion.current;
    const clean = cleanContext(context);

    setRewriteLoading(true);
    setRewriteError(null);
    setRewrites(null);

    try {
      const response = await api.rewrite({
        message: draft,
        context: clean,
        relationship_type: relationship,
        confirmed_intent: intent.trim(),
        styles: ["direct", "warm", "formal"],
        redact_pii: redactPii,
      });
      if (rewriteToken.current !== token || inputVersion.current !== version) {
        return;
      }
      setRewrites(response);
      setPiiCount(response.pii.count);
    } catch (error) {
      if (rewriteToken.current !== token) return;
      setRewriteError(messageOf(error));
    } finally {
      if (rewriteToken.current === token) {
        setRewriteLoading(false);
      }
    }
  }

  function handleConfirmIntent(intent: string) {
    if (isStale) {
      setRewriteError(
        "Your draft or context changed. Re-analyze before generating rewrites.",
      );
      return;
    }
    if (intent.trim().length < 3) return;
    setConfirmedIntent(intent.trim());
    setActiveTab("rewrite");
    void runRewrite(intent);
  }

  function handleEditIntent() {
    rewriteToken.current += 1;
    setRewriteLoading(false);
    setConfirmedIntent("");
    setRewrites(null);
    setRewriteError(null);
  }

  function handleRegenerate() {
    if (isStale) {
      setRewriteError(
        "Your draft or context changed. Re-analyze before generating rewrites.",
      );
      return;
    }
    if (!confirmedIntent) return;
    void runRewrite(confirmedIntent);
  }

  useEffect(() => {
    if (!analysis || analysisLoading) return;
    if (!window.matchMedia("(max-width: 1023px)").matches) return;
    const reduceMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    resultsRef.current?.scrollIntoView({
      behavior: reduceMotion ? "auto" : "smooth",
      block: "start",
    });
  }, [analysis, analysisLoading]);

  const tabs: TabDefinition<TabKey>[] = [
    {
      id: "interpretations",
      label: "Readings",
      icon: <MessageSquare className="h-3.5 w-3.5" />,
      count: analysis?.interpretations.length,
    },
    {
      id: "comparison",
      label: "Context",
      icon: <Split className="h-3.5 w-3.5" />,
    },
    {
      id: "simulator",
      label: "Simulator",
      icon: <Users className="h-3.5 w-3.5" />,
      preview: true,
    },
    {
      id: "rewrite",
      label: "Rewrite",
      icon: <Wand className="h-3.5 w-3.5" />,
    },
  ];

  const showFullAnalysis =
    analysis && !analysis.safety.flagged && !analysis.meta.analysis_skipped;

  const panels = analysis
    ? {
        interpretations: <InterpretationsPanel analysis={analysis} />,
        comparison: <ComparisonPanel analysis={analysis} />,
        simulator: (
          <SimulatorPanel
            simulation={simulation}
            loading={simulationLoading}
            error={simulationError}
            onSimulate={(personas) => void handleSimulate(personas)}
          />
        ),
        rewrite: (
          <RewritePanel
            analysis={analysis}
            confirmedIntent={confirmedIntent}
            rewrites={rewrites}
            loading={rewriteLoading}
            error={rewriteError}
            onConfirmIntent={handleConfirmIntent}
            onEditIntent={handleEditIntent}
            onRegenerate={handleRegenerate}
          />
        ),
      }
    : null;

  const announcement = analysisLoading
    ? "Analyzing the message."
    : simulationLoading
      ? "Running reader simulations."
      : rewriteLoading
        ? "Rewriting and verifying."
        : analysis
          ? `Analysis complete. ${analysis.interpretations.length} readings.`
          : "";

  return (
    <div className="min-h-screen">
      <Header provider={provider} online={online} />

      <main className="mx-auto w-full max-w-[1500px] px-4 pb-16 sm:px-6 lg:px-8">
        <section className="flex flex-col gap-5 py-6 sm:py-8 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-3xl">
            <p className="eyebrow">IntentMirror · Phase 1 workspace</p>
            <h1 className="mt-2 font-display text-[2.1rem] font-semibold leading-[1.08] tracking-tight text-ink sm:text-[2.75rem]">
              Say what you mean.{" "}
              <span className="text-muted">See what it could mean to them.</span>
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-relaxed text-ink-soft sm:text-[15px]">
              A private space to stress-test a message: plausible readings, honest
              uncertainty, context effects, and rewrites that keep your confirmed
              meaning.
            </p>
          </div>
          <div className="hidden shrink-0 flex-wrap justify-end gap-1.5 lg:flex">
            {["No mind-reading", "Intent-anchored", "Verified rewrites"].map(
              (label) => (
                <span
                  key={label}
                  className="rounded-full border border-line bg-surface/70 px-3 py-1.5 text-[11px] font-medium text-ink-soft"
                >
                  {label}
                </span>
              ),
            )}
          </div>
        </section>

        <div className="grid items-start gap-5 lg:grid-cols-[390px_minmax(0,1fr)]">
          <aside className="space-y-4 lg:sticky lg:top-[5.25rem] lg:max-h-[calc(100vh-6.25rem)] lg:overflow-y-auto lg:pr-1 lg:scrollbar-thin">
            <ComposerPanel
              draft={draft}
              onDraftChange={handleDraftChange}
              context={context}
              onContextChange={handleContextChange}
              relationship={relationship}
              onRelationshipChange={handleRelationshipChange}
              onAnalyze={() => void handleAnalyze(false)}
              onLoadExample={loadExample}
              onAddContext={handleAddContext}
              onRemoveContext={handleRemoveContext}
              onClearContext={handleClearContext}
              analyzing={analysisLoading}
              error={analysisError}
              onDismissError={() => setAnalysisError(null)}
              isStale={isStale}
            />
            <PrivacyCard
              redactPii={redactPii}
              onRedactPiiChange={handleRedactChange}
              piiCount={piiCount}
              onClear={clearEverything}
            />
          </aside>

          <section
            aria-label="Analysis workspace"
            className="min-w-0 space-y-4"
            ref={resultsRef}
          >
            <p className="sr-only" aria-live="polite">
              {announcement}
            </p>

            {isStale && analysis ? (
              <StaleBanner onRerun={() => void handleAnalyze(false)} />
            ) : null}

            {analysisLoading ? <AnalysisSkeleton /> : null}

            {!analysisLoading && !analysis ? <IdleState onExample={loadExample} /> : null}

            {!analysisLoading && analysis?.safety.flagged ? (
              <SafetyPanel safety={analysis.safety} />
            ) : null}

            {!analysisLoading &&
            analysis &&
            !analysis.safety.flagged &&
            analysis.meta.analysis_skipped ? (
              <LowRiskPanel
                risk={analysis.risk}
                onForce={() => void handleAnalyze(true)}
                loading={analysisLoading}
              />
            ) : null}

            {!analysisLoading && showFullAnalysis && panels ? (
              <>
                <RiskCard risk={analysis.risk} />
                <Tabs
                  tabs={tabs}
                  active={activeTab}
                  onChange={setActiveTab}
                  panels={panels}
                  label="Analysis views"
                />
              </>
            ) : null}
          </section>
        </div>
      </main>

      <ChatWidget context={chatContext} provider={provider} />

      <footer className="border-t border-line/80 bg-canvas/60">
        <div className="mx-auto flex w-full max-w-[1500px] flex-col gap-2 px-4 py-6 text-[11px] leading-relaxed text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <p>
            Interpretations are plausible readings, not facts about people. No
            accounts, database, or telemetry.
          </p>
          <p className="shrink-0">
            Phase 1 · {provider ? provider.replace(/_/g, " ") : "local demo"} · Your
            conversation is not saved.
          </p>
        </div>
      </footer>
    </div>
  );
}
