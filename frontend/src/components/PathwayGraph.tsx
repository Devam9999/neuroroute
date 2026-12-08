"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Gauge,
  GitCompare,
  Lock,
  MessageSquare,
  Pause,
  Play,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { useViewMode } from "@/context/ViewModeContext";
import {
  L,
  ROUTES,
  STAGE_SIMPLE_SUBTITLES,
  STAGES as EXPLAIN_STAGES,
  type LabelMode,
  type StageKey,
} from "@/content/explain";
import { fmtMoney, fmtRoute, fmtTime, plural } from "@/lib/format";
import type { InferResponse, RoutePath, StepTrace } from "@/types/neuroroute";

function getStageLabel(stageId: string, mode: LabelMode, fallback: string): string {
  if (stageId === "input") return L("stageInput", mode);
  if (stageId === "estimator") return L("stageEstimator", mode);
  if (stageId === "pathway") return L("stagePathway", mode);
  if (stageId === "confidence") return L("stageGate", mode);
  if (stageId === "escalation_verifier") return L("stageEscalation", mode);
  if (stageId === "output") return L("stageOutput", mode);
  return fallback;
}

function getSimpleStageSubtitle(stageId: string, fallback: string): string {
  if (stageId === "input") return STAGE_SIMPLE_SUBTITLES.input;
  if (stageId === "estimator") return STAGE_SIMPLE_SUBTITLES.estimator;
  if (stageId === "pathway") return STAGE_SIMPLE_SUBTITLES.pathway;
  if (stageId === "confidence") return STAGE_SIMPLE_SUBTITLES.gate;
  if (stageId === "escalation_verifier") return STAGE_SIMPLE_SUBTITLES.escalation;
  if (stageId === "output") return STAGE_SIMPLE_SUBTITLES.output;
  return fallback;
}

function getRoutePathText(result: InferResponse, mode: LabelMode): string {
  const path =
    result.route_path && result.route_path.length > 0
      ? result.route_path
      : result.initial_route !== result.route
        ? [result.initial_route, result.route]
        : [result.route];
  return path.map((r) => (mode === "simple" ? fmtRoute(r, "simple") : r)).join(" -> ");
}

function getInspectorSummary(
  stageId: string,
  result: InferResponse,
  mode: LabelMode
): string {
  const isSim = result.execution_mode === "simulated";
  const timeStr = fmtTime(result.total_latency_ms, mode);
  if (stageId === "input") {
    return result.cache_hit ? "Reused a saved answer" : "Received; not asked before";
  }
  if (stageId === "estimator") {
    return result.story?.[0] || result.complexity.reasoning;
  }
  if (stageId === "pathway") {
    const pathText = getRoutePathText(result, mode);
    const escLine = result.story?.find((l) => l.includes("passed up"));
    return escLine ? `${pathText} — ${escLine}` : pathText;
  }
  if (stageId === "confidence" || stageId === "consistency") {
    const pct = Math.min(95, Math.round(result.confidence * 100));
    const thr = Math.round((result.active_threshold ?? 0.75) * 100);
    const routeName = fmtRoute(result.initial_route, mode);
    const gateLine = result.story?.find(
      (l) => l.includes("sure") || l.includes("passed up")
    );
    return gateLine || `${routeName} was ${pct}% sure; needs ${thr}%`;
  }
  if (stageId === "escalation_verifier") {
    if (result.verifier_verdict) {
      return result.verifier_verdict.replace(/^(PASS|FAIL):\s*/i, "");
    }
    if (result.escalated) {
      return result.escalation_reason || "Asked a stronger model for a second opinion";
    }
    return "Not used for this question";
  }
  if (stageId === "output") {
    if (result.cache_hit) {
      return mode === "simple"
        ? "Reused a saved answer instantly"
        : "cache hit, 0 tokens";
    }
    if (mode === "simple") {
      const source = isSim
        ? "the built-in engine"
        : result.route === "fast"
          ? "the quick model"
          : "the stronger model";
      return `Answer from ${source} in ${timeStr}`;
    }
    const modelStep = [...result.steps]
      .reverse()
      .find((s) => s.node_type === "model" && s.detail.includes("Model="));
    const modelMatch = modelStep?.detail.match(/Model=([^,]+)/);
    const modelName = isSim
      ? "built-in engine"
      : modelMatch?.[1] || result.route;
    return `Answer from ${modelName} in ${timeStr}`;
  }
  return "";
}

function getSimpleStepRowContent(
  step: StepTrace,
  activeStage: StageNode,
  result: InferResponse
): { label: string; text: string } {
  const routeNames: Record<string, string> = {
    fast: "Quick answer",
    moderate: "Look it up",
    high_risk: "Careful analysis",
  };

  if (step.node_type === "escalation") {
    const routeSource = `${step.name} ${step.detail}`;
    const arrowMatch = routeSource.match(/\b(fast|moderate|high_risk)\s*->\s*(fast|moderate|high_risk)\b/i);
    const fromRoute = arrowMatch ? routeNames[arrowMatch[1].toLowerCase()] || arrowMatch[1] : "Earlier step";
    const toRoute = arrowMatch ? routeNames[arrowMatch[2].toLowerCase()] || arrowMatch[2] : "stronger model";
    const confMatch = step.detail.match(/([0-9.]+)\s*<\s*(?:threshold\s*)?([0-9.]+)/i);
    if (confMatch) {
      const pct = Math.round(parseFloat(confMatch[1]) * 100);
      const thr = Math.round(parseFloat(confMatch[2]) * 100);
      return {
        label: "Passed up",
        text: `${fromRoute} was ${pct}% sure (needs ${thr}%), so it went to ${toRoute}`,
      };
    }
    const storyEscalation = (result.story || []).find((line) =>
      /passed up/i.test(line)
    );
    return {
      label: "Passed up",
      text: storyEscalation || `${fromRoute} passed this up to ${toRoute} for extra care`,
    };
  }

  if (step.node_type === "verifier") {
    const verifierMode =
      result.verifier_mode ??
      (result.execution_mode === "simulated" ? "skipped_offline" : "live");
    if (verifierMode === "failed") {
      return {
        label: "Second check",
        text: "The second check could not run because the AI was busy, so this answer was not independently checked.",
      };
    }
    if (verifierMode === "skipped_offline" || /skipped/i.test(step.detail)) {
      return {
        label: "Second check",
        text: "Verification runs only with the live AI.",
      };
    }
    const cleanVerdict = (result.verifier_verdict || step.detail)
      .replace(/^(?:PASS|FAIL)\s*:\s*/i, "")
      .replace(/\s*\(score=[^)]+\)\s*$/i, "")
      .trim();
    return {
      label: "Second check",
      text: cleanVerdict || "The answer is consistent with the question and sources.",
    };
  }

  return {
    label: getStageLabel(activeStage.id, "simple", activeStage.label),
    text: getInspectorSummary(activeStage.id, result, "simple"),
  };
}

function getPlainStepDetail(detail: string, stageId: string, fallback: string): string {
  if (/gemini|high_risk|rag_|ast|_[a-z]|[A-Z]+_[A-Z]+|\$0\.| ms\b|\btok\b/i.test(detail)) {
    return getSimpleStageSubtitle(stageId, fallback);
  }
  return detail;
}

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

const STAGE_EXPLAIN_KEY: Record<string, StageKey> = {
  input: "input",
  estimator: "estimator",
  pathway: "pathway",
  consistency: "gate",
  confidence: "gate",
  escalation_verifier: "escalation",
  budget: "gate",
  output: "output",
};

function describeStageForQuery(stageId: string, result: InferResponse): string {
  if (stageId === "input") {
    return result.cache_hit
      ? "Matched a previous question in memory — returned immediately at zero cost."
      : "No cached match found, so the router evaluated this question fresh.";
  }
  if (stageId === "estimator") {
    return `Scored complexity as ${result.complexity.complexity_level} and picked ${ROUTES[result.initial_route].plain}.`;
  }
  if (stageId === "pathway") {
    if (result.cache_hit) return "Skipped because memory already had the answer.";
    if (result.rag_sources.length > 0) {
      return `Used ${ROUTES[result.route].plain} and retrieved ${result.rag_sources.length} ${plural(result.rag_sources.length, "document", "documents")}.`;
    }
    if (result.tool_outputs.length > 0) {
      return `Used ${ROUTES[result.route].plain} with the exact calculator (${result.tool_outputs[0].expression} = ${result.tool_outputs[0].result}).`;
    }
    return `Answered via ${ROUTES[result.route].plain}.`;
  }
  if (stageId === "confidence" || stageId === "consistency" || stageId === "budget") {
    const pct = Math.round(result.confidence * 100);
    const reqPct = Math.round((result.active_threshold ?? 0.75) * 100);
    return result.escalated
      ? `Confidence was ${pct}% (below ${reqPct}%), triggering a second opinion.`
      : `Confidence was ${pct}% (passed the ${reqPct}% bar).`;
  }
  if (stageId === "escalation_verifier") {
    if (result.escalated) {
      return `Upgraded from ${ROUTES[result.initial_route].plain} to ${ROUTES[result.route].plain} for a reliable answer.`;
    }
    if (result.verifier_verdict) {
      return `Separate checker AI reviewed the answer: ${result.verifier_verdict}.`;
    }
    return "Not needed — the first answer was already confident enough.";
  }
  const sec = fmtTime(result.total_latency_ms, "simple");
  return `Completed in ${sec} (${Math.round(result.baseline_comparison.cost_saved_pct)}% cheaper than always using the stronger model).`;
}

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
  const [walkthroughOpen, setWalkthroughOpen] = useState<boolean>(false);
  const [walkthroughIdx, setWalkthroughIdx] = useState<number>(0);
  const [walkthroughPlaying, setWalkthroughPlaying] = useState<boolean>(false);

  useEffect(() => {
    setWalkthroughOpen(false);
    setWalkthroughPlaying(false);
    setWalkthroughIdx(0);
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

  useEffect(() => {
    if (!walkthroughOpen) return;
    const stage = visibleStages[walkthroughIdx];
    if (stage) {
      setSelectedStageId(stage.id);
    }
  }, [walkthroughOpen, walkthroughIdx, visibleStages]);

  useEffect(() => {
    if (!walkthroughOpen || !walkthroughPlaying) return;
    const timer = window.setInterval(() => {
      setWalkthroughIdx((prev) => {
        if (prev >= visibleStages.length - 1) {
          setWalkthroughPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, 1200);
    return () => window.clearInterval(timer);
  }, [walkthroughOpen, walkthroughPlaying, visibleStages.length]);

  const startWalkthrough = () => {
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setWalkthroughIdx(0);
    setWalkthroughOpen(true);
    setWalkthroughPlaying(!reduced);
  };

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
              {isSimple
                ? "From memory"
                : result.cache_type === "semantic"
                  ? `SEMANTIC HIT ${(result.cache_similarity ?? 0).toFixed(2)}`
                  : "CACHE HIT · 0 tokens · $0"}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {result && !loading && (
            <button
              type="button"
              onClick={startWalkthrough}
              className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs font-medium text-zinc-200 transition hover:border-zinc-500 hover:text-white"
            >
              <Play className="h-3 w-3 text-emerald-400" />
              Walk me through it
            </button>
          )}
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
          const isWalkthroughActive =
            walkthroughOpen && visibleStages[walkthroughIdx]?.id === stage.id;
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
                  isWalkthroughActive
                    ? "ring-2 ring-emerald-400/90 shadow-md"
                    : isSelected
                      ? "ring-1 ring-zinc-300/70 shadow-sm"
                      : "hover:border-zinc-500"
                }`}
              >
                <div className="flex items-center justify-between">
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span className="font-mono text-[11px] tabular-nums opacity-85">
                    {isSimple
                      ? !result
                        ? "—"
                        : skipped
                          ? "Not needed"
                          : stage.id === "escalation_verifier"
                            ? result.escalated
                              ? "Used"
                              : "Checked"
                            : "Done"
                      : result && !skipped && stageSteps.length > 0
                        ? `${stageLatency.toFixed(1)}ms`
                        : skipped
                          ? "Not needed"
                          : "—"}
                  </span>
                </div>
                <div className="mt-2 text-xs font-semibold leading-tight tracking-tight">
                  {getStageLabel(stage.id, viewMode, stage.label)}
                </div>
                <div className="mt-0.5 text-[11px] opacity-70">
                  {isSimple
                    ? stage.id === "pathway" && result
                      ? getRoutePathText(result, "simple")
                      : stage.id === "input" && result?.cache_hit
                        ? "From memory"
                        : stage.id === "escalation_verifier"
                          ? result?.escalated
                            ? "Second opinion used"
                            : skipped
                              ? "Not needed"
                              : "Reviewed"
                          : getSimpleStageSubtitle(stage.id, stage.subtitle)
                    : stage.id === "pathway" && result && result.route_path && result.route_path.length > 1
                      ? getRoutePathText(result, "engineer")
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

      {/* Step-by-Step Story Walkthrough Card */}
      {walkthroughOpen && result && (() => {
        const curStage = visibleStages[walkthroughIdx] ?? visibleStages[0];
        const explainKey = STAGE_EXPLAIN_KEY[curStage.id] ?? "input";
        const stageCopy = EXPLAIN_STAGES[explainKey];
        return (
          <div className="mt-3.5 space-y-2.5 rounded-lg border border-emerald-500/40 bg-emerald-500/[0.06] p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-300">
                  Step {walkthroughIdx + 1} of {visibleStages.length}
                </span>
                <span className="text-xs font-semibold text-zinc-100">
                  {stageCopy.plain}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  disabled={walkthroughIdx === 0}
                  onClick={() => {
                    setWalkthroughPlaying(false);
                    setWalkthroughIdx((i) => Math.max(0, i - 1));
                  }}
                  aria-label="Previous walkthrough step"
                  className="inline-flex items-center gap-1 rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-200 hover:border-zinc-500 disabled:opacity-40"
                >
                  <ChevronLeft className="h-3 w-3" />
                  Prev
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (
                      !walkthroughPlaying &&
                      walkthroughIdx >= visibleStages.length - 1
                    ) {
                      setWalkthroughIdx(0);
                    }
                    setWalkthroughPlaying((p) => !p);
                  }}
                  className="inline-flex items-center gap-1 rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-200 hover:border-zinc-500"
                >
                  {walkthroughPlaying ? (
                    <>
                      <Pause className="h-3 w-3 text-amber-300" />
                      Pause
                    </>
                  ) : (
                    <>
                      <Play className="h-3 w-3 text-emerald-400" />
                      Play
                    </>
                  )}
                </button>
                <button
                  type="button"
                  disabled={walkthroughIdx >= visibleStages.length - 1}
                  onClick={() => {
                    setWalkthroughPlaying(false);
                    setWalkthroughIdx((i) =>
                      Math.min(visibleStages.length - 1, i + 1)
                    );
                  }}
                  aria-label="Next walkthrough step"
                  className="inline-flex items-center gap-1 rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-200 hover:border-zinc-500 disabled:opacity-40"
                >
                  Next
                  <ChevronRight className="h-3 w-3" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setWalkthroughOpen(false);
                    setWalkthroughPlaying(false);
                  }}
                  aria-label="Exit walkthrough"
                  className="inline-flex items-center gap-1 rounded border border-zinc-800 bg-[#09090B] px-2 py-1 text-[11px] text-zinc-300 hover:border-zinc-600"
                >
                  <X className="h-3 w-3" />
                  Exit walkthrough
                </button>
              </div>
            </div>
            <p className="text-xs text-zinc-300">{stageCopy.oneLiner}</p>
            <p className="rounded border border-zinc-800/80 bg-[#09090B]/80 px-2.5 py-1.5 text-xs text-emerald-200">
              {describeStageForQuery(curStage.id, result)}
            </p>
          </div>
        );
      })()}

      {/* Execution Inspector */}
      <div className="mt-3.5 rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-2">
          <span className="text-xs font-medium text-zinc-200">
            Inspector · <span className="text-zinc-400">{getStageLabel(activeStage.id, viewMode, activeStage.label)}</span>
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
            {isSimple
              ? "Ask a question or pick an example above to see each step."
              : "Run an inference query or choose a preset to watch node-by-node execution."}
          </p>
        ) : matchedSteps.length === 0 || activeStage.id === "output" ? (
          <p className="mt-2.5 text-xs text-zinc-300">
            {getInspectorSummary(activeStage.id, result, viewMode)}
          </p>
        ) : (
          <div className="mt-2.5 space-y-1.5">
            <p className="text-xs text-zinc-300">
              {getInspectorSummary(activeStage.id, result, viewMode)}
            </p>
            {(() => {
              const seenTexts = new Set<string>();
              return matchedSteps.map((step) => {
                const simpleContent = isSimple
                  ? getSimpleStepRowContent(step, activeStage, result)
                  : null;
                const rowLabel = simpleContent ? simpleContent.label : step.name;
                const rowText = simpleContent ? simpleContent.text : step.detail;
                if (isSimple) {
                  if (seenTexts.has(rowText)) {
                    return null;
                  }
                  seenTexts.add(rowText);
                }
                const hideMetrics = step.latency_ms === 0 && step.cost_usd === 0;
                return (
              <div
                key={step.step_id}
                className="flex flex-col gap-1.5 rounded-md border border-zinc-800/70 bg-[#111113] px-3 py-2 text-xs sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-zinc-100">
                      {rowLabel}
                    </span>
                    {!isSimple && (
                      <>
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
                      </>
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-zinc-400">
                    {rowText}
                  </p>
                </div>
                {!hideMetrics && (isSimple ? (
                  <div className="flex shrink-0 items-center gap-3 font-mono text-[11px] text-zinc-300 tabular-nums">
                    <span>
                      {step.node_type === "cache"
                        ? "Instant"
                        : fmtTime(step.latency_ms, "simple")}
                    </span>
                    <span className="text-zinc-400">·</span>
                    <span title={`$${step.cost_usd.toFixed(6)} USD`}>
                      {fmtMoney(step.cost_usd, "simple")}
                    </span>
                  </div>
                ) : (
                  <div className="flex shrink-0 items-center gap-3 font-mono text-[11px] text-zinc-300 tabular-nums">
                    <span>{step.latency_ms.toFixed(1)} ms</span>
                    <span className="text-zinc-400">·</span>
                    <span>{step.tokens_used} tok</span>
                    <span className="text-zinc-400">·</span>
                    <span>${step.cost_usd.toFixed(6)}</span>
                  </div>
                ))}
              </div>
                );
              });
            })()}
          </div>
        )}
      </div>
    </section>
  );
}
