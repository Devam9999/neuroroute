"use client";

import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Gauge,
  MessageSquare,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type { InferResponse, StepTrace } from "@/types/neuroroute";

interface PathwayGraphProps {
  result: InferResponse | null;
  loading: boolean;
}

interface StageNode {
  id: string;
  label: string;
  subtitle: string;
  icon: typeof Cpu;
  matchSteps: (steps: StepTrace[], res: InferResponse) => StepTrace[];
  isActive: (res: InferResponse) => boolean;
  isEscalated?: (res: InferResponse) => boolean;
}

const STAGES: StageNode[] = [
  {
    id: "input",
    label: "Input",
    subtitle: "Query & Budget",
    icon: MessageSquare,
    matchSteps: (steps) => steps.filter((s) => s.node_type === "input"),
    isActive: () => true,
  },
  {
    id: "estimator",
    label: "Complexity Estimator",
    subtitle: "Score & Risk",
    icon: Gauge,
    matchSteps: (steps) =>
      steps.filter((s) => s.node_type === "estimator" || s.node_type === "planner"),
    isActive: () => true,
  },
  {
    id: "pathway",
    label: "Pathway / Tools",
    subtitle: "Model + RAG / Sandbox",
    icon: Cpu,
    matchSteps: (steps) =>
      steps.filter(
        (s) =>
          s.node_type === "model" ||
          s.node_type === "rag" ||
          s.node_type === "tool"
      ),
    isActive: () => true,
  },
  {
    id: "confidence",
    label: "Confidence Check",
    subtitle: "Threshold ≥ 0.75",
    icon: Sparkles,
    matchSteps: (steps) => steps.filter((s) => s.node_type === "confidence"),
    isActive: () => true,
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
    isActive: (res) => res.escalated || res.route === "high_risk",
    isEscalated: (res) => res.escalated,
  },
  {
    id: "output",
    label: "Output",
    subtitle: "Final Response",
    icon: CheckCircle2,
    matchSteps: (steps) => steps.filter((s) => s.node_type === "output"),
    isActive: () => true,
  },
];

export function PathwayGraph({ result, loading }: PathwayGraphProps) {
  const [selectedStageId, setSelectedStageId] = useState<string>("pathway");

  const activeStage =
    STAGES.find((s) => s.id === selectedStageId) ?? STAGES[2];
  const matchedSteps = result ? activeStage.matchSteps(result.steps, result) : [];

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Live Execution Pathway Graph
          </h2>
          {loading && (
            <span className="rounded-full bg-cyan-500/15 px-2.5 py-0.5 text-xs font-medium text-cyan-300">
              Executing…
            </span>
          )}
        </div>
        {result?.escalated && (
          <div className="flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/15 px-3 py-1 text-xs font-medium text-amber-300">
            <AlertTriangle className="h-3.5 w-3.5" />
            <span>
              Escalated ({result.initial_route} → {result.route}) · confidence{" "}
              {result.confidence.toFixed(2)} &lt; 0.75
            </span>
          </div>
        )}
      </div>

      {/* 6-node horizontal flow */}
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-6">
        {STAGES.map((stage, idx) => {
          const Icon = stage.icon;
          const active = result ? stage.isActive(result) : false;
          const escalated = result && stage.isEscalated ? stage.isEscalated(result) : false;
          const stageSteps = result ? stage.matchSteps(result.steps, result) : [];
          const stageLatency = stageSteps.reduce((acc, s) => acc + s.latency_ms, 0);
          const isSelected = selectedStageId === stage.id;

          let cardStyle =
            "border-slate-800 bg-slate-950/60 text-slate-400";
          if (result) {
            if (escalated) {
              cardStyle =
                "border-amber-500/60 bg-amber-500/10 text-amber-200";
            } else if (active) {
              cardStyle =
                "border-emerald-500/50 bg-emerald-500/10 text-emerald-100";
            } else {
              cardStyle =
                "border-slate-800/70 bg-slate-950/30 text-slate-500 opacity-60";
            }
          }

          return (
            <div key={stage.id} className="relative flex items-center gap-2">
              <button
                type="button"
                onClick={() => setSelectedStageId(stage.id)}
                className={`w-full rounded-lg border p-3 text-left transition ${cardStyle} ${
                  isSelected ? "ring-2 ring-cyan-400/70" : "hover:border-slate-600"
                }`}
              >
                <div className="flex items-center justify-between">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="text-[11px] font-mono opacity-80">
                    {result && stageSteps.length > 0
                      ? `${stageLatency.toFixed(1)} ms`
                      : active || !result
                        ? "—"
                        : "skipped"}
                  </span>
                </div>
                <div className="mt-2 text-xs font-semibold leading-tight">
                  {stage.label}
                </div>
                <div className="mt-0.5 text-[11px] opacity-75">
                  {stage.subtitle}
                </div>
              </button>
              {idx < STAGES.length - 1 && (
                <ArrowRight className="hidden h-4 w-4 shrink-0 text-slate-600 lg:block" />
              )}
            </div>
          );
        })}
      </div>

      {/* Execution Inspector */}
      <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/70 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2">
          <span className="text-xs font-semibold text-slate-300">
            Execution Inspector — {activeStage.label}
          </span>
          <span className="text-[11px] text-slate-400">
            Click any node above to inspect step latency, tokens, and cost
          </span>
        </div>

        {!result ? (
          <p className="mt-2 text-xs text-slate-500">
            Run an inference query or select a preset to inspect live node execution.
          </p>
        ) : matchedSteps.length === 0 ? (
          <p className="mt-2 text-xs text-slate-500">
            This stage was skipped for the{" "}
            <span className="font-mono text-slate-300">{result.route}</span>{" "}
            pathway.
          </p>
        ) : (
          <div className="mt-2 space-y-2">
            {matchedSteps.map((step) => (
              <div
                key={step.step_id}
                className="flex flex-col gap-1 rounded border border-slate-800/80 bg-slate-900/60 p-2.5 text-xs sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-slate-100">
                      {step.name}
                    </span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
                      {step.tier}
                    </span>
                    <span
                      className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                        step.status === "escalated"
                          ? "bg-amber-500/20 text-amber-300"
                          : "bg-emerald-500/15 text-emerald-300"
                      }`}
                    >
                      {step.status}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-400">{step.detail}</p>
                </div>
                <div className="flex shrink-0 items-center gap-3 font-mono text-[11px] text-slate-300">
                  <span>{step.latency_ms.toFixed(1)} ms</span>
                  <span>{step.tokens_used} tok</span>
                  <span>${step.cost_usd.toFixed(6)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
