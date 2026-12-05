"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Gauge,
  GitCompare,
  Lock,
  MessageSquare,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useViewMode } from "@/context/ViewModeContext";
import { ROUTES, STAGES as EXPLAIN_STAGES } from "@/content/explain";
import type { InferResponse, RoutePath, StepTrace } from "@/types/neuroroute";

interface PathwayGraphProps {
  result: InferResponse | null;
  streamingSteps?: StepTrace[];
  loading: boolean;
}

interface StageNode {
  id: string;
  label: string;
  subtitle: string;
  icon: typeof Cpu;
  matchSteps: (steps: StepTrace[]) => StepTrace[];
  isActive: (res: InferResponse) => boolean;
  isEscalated?: (res: InferResponse) => boolean;
}

const STAGES: StageNode[] = [
  {
    id: "input",
    label: "Input",
    subtitle: "Query & Cache",
    icon: MessageSquare,
    matchSteps: (steps) =>
      steps.filter((s) => s.node_type === "input" || s.node_type === "cache"),
    isActive: () => true,
  },
  {
    id: "estimator",
    label: "Estimator",
    subtitle: "Complexity & Policy",
    icon: Gauge,
    matchSteps: (steps) =>
      steps.filter((s) => s.node_type === "estimator" || s.node_type === "planner"),
    isActive: (res) => !res.cache_hit,
  },
  {
    id: "pathway",
    label: "Pathway / Tools",
    subtitle: "Model + RAG / AST",
    icon: Cpu,
    matchSteps: (steps) =>
      steps.filter(
        (s) =>
          s.node_type === "model" ||
          s.node_type === "rag" ||
          s.node_type === "tool"
      ),
    isActive: (res) => !res.cache_hit,
  },
  {
    id: "consistency",
    label: "Consistency",
    subtitle: "Hallucination Check",
    icon: GitCompare,
    matchSteps: (steps) => steps.filter((s) => s.node_type === "consistency"),
    isActive: (res) =>
      !res.cache_hit && res.steps.some((s) => s.node_type === "consistency"),
    isEscalated: (res) =>
      res.steps.some(
        (s) => s.node_type === "consistency" && s.status === "escalated"
      ),
  },
  {
    id: "confidence",
    label: "Confidence Gate",
    subtitle: "Threshold ≥ 0.75",
    icon: Sparkles,
    matchSteps: (steps) =>
      steps.filter((s) => s.node_type === "confidence" || s.node_type === "gate"),
    isActive: (res) => !res.cache_hit,
    isEscalated: (res) => res.escalated,
  },
  {
    id: "escalation_verifier",
    label: "Escalation / Verifier",
    subtitle: "Upgrade or Audit",
    icon: ShieldCheck,
    matchSteps: (steps) =>
      steps.filter(
        (s) => s.node_type === "escalation" || s.node_type === "verifier"
      ),
    isActive: (res) =>
      !res.cache_hit && (res.escalated || res.route === "high_risk"),
    isEscalated: (res) => res.escalated,
  },
  {
    id: "output",
    label: "Output",
    subtitle: "Response & Trace",
    icon: CheckCircle2,
    matchSteps: (steps) =>
      steps.filter((s) => s.node_type === "output" || s.node_type === "cache"),
    isActive: () => true,
  },
];

function tierAccent(route: RoutePath, escalated: boolean) {
  if (escalated) {
    return {
      card: "border-amber-500/50 bg-amber-500/[0.08] text-amber-100",
      stroke: "#f59e0b",
      badge: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    };
  }
  if (route === "fast") {
    return {
      card: "border-emerald-500/45 bg-emerald-500/[0.07] text-emerald-100",
      stroke: "#10b981",
      badge: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    };
  }
  if (route === "moderate") {
    return {
      card: "border-sky-500/45 bg-sky-500/[0.07] text-sky-100",
      stroke: "#0ea5e9",
      badge: "bg-sky-500/15 text-sky-300 border-sky-500/30",
    };
  }
  return {
    card: "border-violet-500/45 bg-violet-500/[0.08] text-violet-100",
    stroke: "#8b5cf6",
    badge: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  };
}

const BUDGET_STAGE: StageNode = {
  id: "budget",
  label: "Budget Cap",
  subtitle: "Escalation Halted",
  icon: Lock,
  matchSteps: (steps) => steps.filter((s) => s.node_type === "budget"),
  isActive: (res) =>
    !!res.budget_capped || res.steps.some((s) => s.node_type === "budget"),
  isEscalated: (res) =>
    !!res.budget_capped || res.steps.some((s) => s.node_type === "budget"),
};

export function PathwayGraph({
  result,
  streamingSteps = [],
  loading,
}: PathwayGraphProps) {
  const { viewMode } = useViewMode();
  const isSimple = viewMode === "simple";
  const [selectedStageId, setSelectedStageId] = useState<string>("pathway");
  const showBudgetNode =
    !isSimple &&
    Boolean(
      result?.budget_capped ||
        result?.steps.some((s) => s.node_type === "budget") ||
        streamingSteps.some((s) => s.node_type === "budget")
    );
  const simpleStages = STAGES.filter((s) =>
    ["input", "pathway", "escalation_verifier", "output"].includes(s.id)
  );
  const visibleStages = isSimple
    ? simpleStages
    : showBudgetNode
      ? [...STAGES.slice(0, 5), BUDGET_STAGE, ...STAGES.slice(5)]
      : STAGES;
  const [playbackIdx, setPlaybackIdx] = useState<number>(visibleStages.length - 1);

  useEffect(() => {
    if (!result) {
      setPlaybackIdx(-1);
      return;
    }
    if (result.escalated) {
      setSelectedStageId("escalation_verifier");
    } else if (result.cache_hit) {
      setSelectedStageId("input");
    } else {
      setSelectedStageId("pathway");
    }
    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion) {
      setPlaybackIdx(visibleStages.length - 1);
      return;
    }
    setPlaybackIdx(0);
    let step = 0;
    const maxStep = visibleStages.length - 1;
    const timer = window.setInterval(() => {
      step += 1;
      setPlaybackIdx(step);
      if (step >= maxStep) {
        window.clearInterval(timer);
      }
    }, 120);
    return () => window.clearInterval(timer);
  }, [result?.trace_id, visibleStages.length]);

  const activeStage =
    visibleStages.find((s) => s.id === selectedStageId) ?? visibleStages[2];
  const currentSteps = result ? result.steps : streamingSteps;
  const matchedSteps = activeStage.matchSteps(currentSteps);

  return (
    <section className="rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
      <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
            Execution Pathway
          </h2>
          {loading && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 font-mono text-[11px] text-sky-300">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-sky-400 motion-reduce:animate-none" />
              routing…
            </span>
          )}
          {result?.cache_hit && (
            <span
              title={
                result.cache_type === "semantic" && result.cached_query
                  ? `Matched cached query: "${result.cached_query}"`
                  : undefined
              }
              className="rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[11px] font-medium text-emerald-300"
            >
              {result.cache_type === "semantic"
                ? `SEMANTIC HIT ${(result.cache_similarity ?? 0).toFixed(2)}`
                : "CACHE HIT · 0 tokens · $0"}
            </span>
          )}
        </div>

        {result?.escalated && (
          <div className="flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/15 px-3 py-0.5 text-xs font-medium text-amber-300 tabular-nums">
            <AlertTriangle className="h-3.5 w-3.5" />
            <span>
              {isSimple
                ? `Asked ${ROUTES[result.route].plain} for a second opinion`
                : `Escalated ${result.initial_route} → ${result.route} · conf ${result.confidence.toFixed(2)} < ${(result.active_threshold ?? 0.75).toFixed(2)}`}
            </span>
          </div>
        )}
      </div>

      {/* 6/7-node horizontal pipeline with SVG connectors (horizontal scroll strip < md) */}
      <div className="flex snap-x gap-2 overflow-x-auto pb-2 md:overflow-visible md:pb-0 lg:items-center lg:gap-0">
        {visibleStages.map((stage, idx) => {
          const Icon = stage.icon;
          const stageSteps = stage.matchSteps(currentSteps);
          const reached = result ? idx <= playbackIdx : stageSteps.length > 0;
          const active = result
            ? stage.isActive(result) && reached
            : loading && stageSteps.length > 0;
          const skipped = result ? !stage.isActive(result) : false;
          const escalated = result
            ? Boolean(stage.isEscalated && stage.isEscalated(result) && reached)
            : stageSteps.some((s) => s.status === "escalated" || s.status === "capped");
          const stageLatency = stageSteps.reduce((acc, s) => acc + s.latency_ms, 0);
          const isSelected = selectedStageId === stage.id;
          const accent = result
            ? tierAccent(result.route, escalated)
            : escalated
              ? tierAccent("fast", true)
              : { card: "border-sky-500/45 bg-sky-500/[0.07] text-sky-100", stroke: "#0ea5e9", badge: "" };

          let cardClass =
            "border-zinc-800/80 bg-[#09090B]/80 text-zinc-400";
          if (result) {
            if (stage.id === "input" && result.cache_hit) {
              cardClass =
                "border-emerald-500/50 bg-emerald-500/[0.10] text-emerald-100";
            } else if (skipped) {
              cardClass =
                "border-zinc-800/50 bg-zinc-950/30 text-zinc-600 opacity-45";
            } else if (active) {
              cardClass = accent.card;
            }
          } else if (active) {
            cardClass = accent.card;
          }

          return (
            <div
              key={stage.id}
              className="flex w-40 shrink-0 snap-start items-center md:w-auto md:flex-1"
            >
              <button
                type="button"
                onClick={() => setSelectedStageId(stage.id)}
                aria-label={`Inspect ${stage.label} step`}
                className={`w-full cursor-pointer rounded-lg border p-3 text-left transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/60 ${cardClass} ${
                  isSelected
                    ? "ring-1 ring-zinc-300/70 shadow-sm"
                    : "hover:border-zinc-500"
                }`}
              >
                <div className="flex items-center justify-between">
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span className="font-mono text-[11px] tabular-nums opacity-85">
                    {result && !skipped && stageSteps.length > 0
                      ? `${stageLatency.toFixed(1)}ms`
                      : skipped
                        ? "Not needed"
                        : "—"}
                  </span>
                </div>
                <div className="mt-2 text-xs font-semibold leading-tight tracking-tight">
                  {isSimple
                    ? stage.id === "input"
                      ? EXPLAIN_STAGES.input.plain
                      : stage.id === "pathway"
                        ? EXPLAIN_STAGES.pathway.plain
                        : stage.id === "escalation_verifier"
                          ? EXPLAIN_STAGES.escalation.plain
                          : EXPLAIN_STAGES.output.plain
                    : stage.label}
                </div>
                <div className="mt-0.5 text-[11px] opacity-70">
                  {isSimple
                    ? stage.id === "pathway" && result
                      ? `${ROUTES[result.route].emoji} ${ROUTES[result.route].plain}`
                      : stage.id === "input" && result?.cache_hit
                        ? "From memory"
                        : stage.id === "escalation_verifier"
                          ? result?.escalated
                            ? "Second opinion used"
                            : skipped
                              ? "Not needed"
                              : "Reviewed"
                          : stage.subtitle
                    : stage.id === "input" && result?.cache_hit
                      ? result.cache_type === "semantic"
                        ? `SEMANTIC HIT ${(result.cache_similarity ?? 0).toFixed(2)}`
                        : "CACHE HIT · 0 tokens · $0"
                      : stage.id === "confidence"
                        ? (() => {
                            const activeThreshold = result?.active_threshold ?? 0.75;
                            const isLearned = Math.abs(activeThreshold - 0.75) > 1e-6;
                            return `Threshold ≥ ${activeThreshold.toFixed(2)}${isLearned ? " (learned)" : ""}`;
                          })()
                        : stage.subtitle}
                </div>
              </button>

              {idx < visibleStages.length - 1 && (
                <div className="hidden h-6 w-6 shrink-0 items-center justify-center lg:flex">
                  <svg
                    viewBox="0 0 24 12"
                    className="h-3 w-6 overflow-visible"
                    aria-hidden="true"
                  >
                    <line
                      x1="0"
                      y1="6"
                      x2="24"
                      y2="6"
                      stroke={active ? accent.stroke : "#27272a"}
                      strokeWidth="1.5"
                      className={active ? "animate-dash-flow motion-reduce:animate-none" : ""}
                    />
                    {active && (
                      <circle cx="18" cy="6" r="2.2" fill={accent.stroke} />
                    )}
                  </svg>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Execution Inspector */}
      <div className="mt-3.5 rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-2">
          <span className="text-xs font-medium text-zinc-200">
            Inspector · <span className="text-zinc-400">{activeStage.label}</span>
          </span>
          <div className="flex items-center gap-2 text-[11px] text-zinc-400">
            {!isSimple && result?.confidence_method && (
              <span className="rounded border border-zinc-800 bg-[#111113] px-2 py-0.5 font-mono text-zinc-300">
                conf_method: {result.confidence_method}
              </span>
            )}
            <span>
              {isSimple
                ? "Click any step to see what happened"
                : "Select any node to inspect step latency, tokens & cost"}
            </span>
          </div>
        </div>

        {!result ? (
          <p className="mt-2.5 text-xs text-zinc-400">
            Run an inference query or choose a preset to watch node-by-node execution.
          </p>
        ) : matchedSteps.length === 0 ? (
          <p className="mt-2.5 text-xs text-zinc-400">
            Skipped for{" "}
            <span className="font-mono text-zinc-300">
              {result.cache_hit ? "cache_hit" : result.route}
            </span>
            .
          </p>
        ) : (
          <div className="mt-2.5 space-y-1.5">
            {matchedSteps.map((step) => (
              <div
                key={step.step_id}
                className="flex flex-col gap-1.5 rounded-md border border-zinc-800/70 bg-[#111113] px-3 py-2 text-xs sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-zinc-100">{step.name}</span>
                    <span className="rounded bg-zinc-800/90 px-1.5 py-0.5 font-mono text-[10px] text-zinc-300">
                      {step.tier}
                    </span>
                    <span
                      className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                        step.status === "failed"
                          ? "bg-rose-500/15 text-rose-300"
                          : step.status === "escalated" || step.status === "capped"
                            ? "bg-amber-500/15 text-amber-300"
                            : "bg-emerald-500/15 text-emerald-300"
                      }`}
                    >
                      {step.status}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-zinc-400">
                    {step.detail}
                  </p>
                </div>
                {!isSimple && (
                  <div className="flex shrink-0 items-center gap-3 font-mono text-[11px] text-zinc-300 tabular-nums">
                    <span>{step.latency_ms.toFixed(1)} ms</span>
                    <span className="text-zinc-400">·</span>
                    <span>{step.tokens_used} tok</span>
                    <span className="text-zinc-400">·</span>
                    <span>${step.cost_usd.toFixed(6)}</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
