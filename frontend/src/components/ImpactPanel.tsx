"use client";

import { useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Play,
  Sparkles,
  Wallet,
} from "lucide-react";
import { USD_TO_INR } from "@/content/explain";
import type {
  BenchmarkResponse,
  LatestBenchmark,
  TelemetryResponse,
} from "@/types/neuroroute";

interface ImpactPanelProps {
  telemetry: TelemetryResponse | null;
  benchmark: BenchmarkResponse | null;
  onRunBenchmark: () => void;
  benchLoading?: boolean;
}

const VOLUME_PRESETS = [
  { label: "10,000 / day", value: 10_000 },
  { label: "100,000 / day", value: 100_000 },
  { label: "1,000,000 / day", value: 1_000_000 },
] as const;

interface NormalizedBenchmark {
  runAt: string;
  totalQueries: number;
  accuracyPct: number;
  neurorouteTotalCostUsd: number;
  fixedTotalCostUsd: number;
  neurorouteAvgLatencyMs: number;
  fixedAvgLatencyMs: number;
  costSavedPct: number;
}

function normalizeBenchmark(
  benchmark: BenchmarkResponse | null,
  latest: LatestBenchmark | null | undefined
): NormalizedBenchmark | null {
  if (benchmark && benchmark.total_queries > 0) {
    return {
      runAt: benchmark.created_at,
      totalQueries: benchmark.total_queries,
      accuracyPct: benchmark.accuracy_pct ?? 100,
      neurorouteTotalCostUsd: benchmark.neuroroute_total_cost_usd,
      fixedTotalCostUsd: benchmark.fixed_total_cost_usd,
      neurorouteAvgLatencyMs: benchmark.neuroroute_avg_latency_ms,
      fixedAvgLatencyMs: benchmark.fixed_avg_latency_ms,
      costSavedPct: benchmark.cost_saved_pct,
    };
  }
  if (latest && latest.total_queries > 0) {
    return {
      runAt: latest.run_at,
      totalQueries: latest.total_queries,
      accuracyPct: latest.accuracy_pct,
      neurorouteTotalCostUsd: latest.neuroroute_total_cost_usd,
      fixedTotalCostUsd: latest.fixed_total_cost_usd,
      neurorouteAvgLatencyMs: latest.neuroroute_avg_latency_ms,
      fixedAvgLatencyMs: latest.fixed_avg_latency_ms,
      costSavedPct: latest.cost_saved_pct,
    };
  }
  return null;
}

function formatRelativeTime(isoString: string): string {
  const parsed = Date.parse(isoString);
  if (Number.isNaN(parsed)) return "recently";
  const diffSec = Math.max(0, Math.floor((Date.now() - parsed) / 1000));
  if (diffSec < 60) return "just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin} min ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr} hr ago`;
  const diffDays = Math.floor(diffHr / 24);
  return `${diffDays} day${diffDays === 1 ? "" : "s"} ago`;
}

const CATEGORY_LABELS: Array<{ key: string; label: string }> = [
  { key: "easy", label: "easy" },
  { key: "rag", label: "company-rule" },
  { key: "high_risk", label: "math" },
  { key: "escalation", label: "vague" },
];

function formatCategoryMix(categories?: Record<string, number>): string {
  if (!categories) {
    return "across easy, company-rule, math, and vague categories";
  }
  const parts = CATEGORY_LABELS.filter(
    ({ key }) => (categories[key] ?? 0) > 0
  ).map(({ key, label }) => `${categories[key]} ${label}`);
  if (parts.length === 0) {
    return "across easy, company-rule, math, and vague categories";
  }
  return `(${parts.join(", ")})`;
}

export function ImpactPanel({
  telemetry,
  benchmark,
  onRunBenchmark,
  benchLoading = false,
}: ImpactPanelProps) {
  const [dailyVolume, setDailyVolume] = useState<number>(100_000);
  const [showMethod, setShowMethod] = useState<boolean>(false);

  const activeBench = normalizeBenchmark(benchmark, telemetry?.latest_benchmark);

  if (!activeBench) {
    const benchSize = telemetry?.benchmark_size;
    const testLabel = benchSize && benchSize > 0 ? `${benchSize}-question` : "benchmark";
    const mixText = formatCategoryMix(telemetry?.benchmark_categories);

    return (
      <section className="rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
                Why this matters
              </h2>
            </div>
            <p className="text-sm font-medium text-zinc-100">
              See what this would save at scale
            </p>
            <p className="max-w-2xl text-xs text-zinc-400">
              Run the {testLabel} test to project monthly savings. It sends a balanced mix of questions {mixText} through NeuroRoute and compares it with always using the stronger model.
            </p>
          </div>
          <button
            type="button"
            onClick={onRunBenchmark}
            disabled={benchLoading}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3.5 py-2 text-xs font-semibold text-emerald-300 transition hover:bg-emerald-500/25 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {benchLoading ? `Running ${testLabel} test...` : `Run the ${testLabel} test`}
          </button>
        </div>
      </section>
    );
  }

  const perQuerySavingUsd =
    (activeBench.fixedTotalCostUsd - activeBench.neurorouteTotalCostUsd) /
    activeBench.totalQueries;
  const monthlyUsd = perQuerySavingUsd * dailyVolume * 30;
  const monthlyInr = monthlyUsd * USD_TO_INR;

  const perQuerySavedSec =
    (activeBench.fixedAvgLatencyMs - activeBench.neurorouteAvgLatencyMs) / 1000;
  const hoursPerMonth = (perQuerySavedSec * dailyVolume * 30) / 3600;

  const passedCount = Math.round(
    (activeBench.accuracyPct / 100) * activeBench.totalQueries
  );
  const accuracyDisplay = Number.isInteger(activeBench.accuracyPct)
    ? String(activeBench.accuracyPct)
    : activeBench.accuracyPct.toFixed(1);

  const formattedInr = new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: 0,
  }).format(Math.round(monthlyInr));
  const formattedUsd = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 0,
  }).format(Math.round(monthlyUsd));
  const formattedHours =
    hoursPerMonth > 0 && hoursPerMonth < 0.1
      ? "< 0.1"
      : new Intl.NumberFormat("en-US", {
          maximumFractionDigits: 1,
        }).format(hoursPerMonth);

  const neuroAvgSec = (activeBench.neurorouteAvgLatencyMs / 1000).toFixed(2);
  const fixedAvgSec = (activeBench.fixedAvgLatencyMs / 1000).toFixed(2);

  return (
    <section className="space-y-3.5 rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-400" aria-hidden="true" />
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
              Why this matters
            </h2>
            <span className="rounded border border-zinc-800 bg-[#09090B] px-2 py-0.5 text-[10px] text-zinc-400">
              Based on the {activeBench.totalQueries}-question test, run {formatRelativeTime(activeBench.runAt)}
            </span>
          </div>
          <p className="mt-1 text-xs text-zinc-300">
            Routing routine questions away from the stronger model cuts API spend and wait time at scale.
          </p>
        </div>

        <div
          role="group"
          aria-label="Daily query volume"
          className="flex flex-wrap gap-1.5"
        >
          {VOLUME_PRESETS.map((preset) => (
            <button
              key={preset.value}
              type="button"
              onClick={() => setDailyVolume(preset.value)}
              aria-pressed={dailyVolume === preset.value}
              className={`rounded-md border px-2.5 py-1 font-mono text-[11px] transition ${
                dailyVolume === preset.value
                  ? "border-emerald-500/40 bg-emerald-500/15 font-semibold text-emerald-300"
                  : "border-zinc-800 bg-[#09090B] text-zinc-400 hover:border-zinc-600 hover:text-zinc-200"
              }`}
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-300">
            <Wallet className="h-3.5 w-3.5" aria-hidden="true" />
            Monthly cost savings
          </div>
          {perQuerySavingUsd > 0 ? (
            <>
              <div className="mt-1.5 font-mono text-base font-semibold tabular-nums text-zinc-100">
                ₹{formattedInr}{" "}
                <span className="text-xs font-normal text-zinc-400">
                  (${formattedUsd})/mo
                </span>
              </div>
              <p className="mt-1 text-[11px] text-zinc-400">
                {Math.round(activeBench.costSavedPct)}% cheaper than sending every question to the stronger model.
              </p>
            </>
          ) : (
            <>
              <div className="mt-1.5 text-sm font-semibold text-amber-300">
                No savings on this mix
              </div>
              <p className="mt-1 text-[11px] text-zinc-400">
                This test mix needed the stronger model for most questions.
              </p>
            </>
          )}
        </div>

        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] font-medium text-sky-300">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            Waiting time saved
          </div>
          {perQuerySavedSec > 0 ? (
            <>
              <div className="mt-1.5 font-mono text-base font-semibold tabular-nums text-zinc-100">
                {formattedHours} hours/month
              </div>
              <p className="mt-1 text-[11px] text-zinc-400">
                Answers take {neuroAvgSec}s on average instead of {fixedAvgSec}s.
              </p>
            </>
          ) : (
            <>
              <div className="mt-1.5 text-sm font-semibold text-amber-300">
                No time saved on this mix
              </div>
              <p className="mt-1 text-[11px] text-zinc-400">
                Careful answers take longer; this mix had many of them.
              </p>
            </>
          )}
        </div>

        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-300">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Accuracy kept
          </div>
          <div className="mt-1.5 font-mono text-base font-semibold tabular-nums text-zinc-100">
            {accuracyDisplay}% correct ({passedCount}/{activeBench.totalQueries})
          </div>
          <p className="mt-1 text-[11px] text-zinc-400">
            Same test, checked automatically: right answers, right documents, exact calculations.
          </p>
        </div>
      </div>

      <p className="text-[11px] text-zinc-400">
        The test uses the built-in answer engine so results are repeatable; routing, escalation and cost logic are the same as live.
      </p>

      <div>
        <button
          type="button"
          onClick={() => setShowMethod((prev) => !prev)}
          aria-expanded={showMethod}
          className="inline-flex items-center gap-1 text-[11px] text-zinc-400 transition hover:text-zinc-200"
        >
          How is this calculated?
          {showMethod ? (
            <ChevronUp className="h-3 w-3" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-3 w-3" aria-hidden="true" />
          )}
        </button>
        {showMethod && (
          <p className="mt-1.5 text-[11px] text-zinc-400">
            Projection = (savings per question in the {activeBench.totalQueries}-question test) x (questions per day) x 30 days. Costs use published per-token model prices; the test mix may differ from your real traffic.
          </p>
        )}
      </div>
    </section>
  );
}
