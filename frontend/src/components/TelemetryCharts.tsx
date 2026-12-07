"use client";

import { useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Info, RotateCcw } from "lucide-react";
import { L, type LabelMode } from "@/content/explain";
import { useViewMode } from "@/context/ViewModeContext";
import { getAdminKey, setAdminKey } from "@/lib/api";
import { fmtConfidence, fmtMoney, fmtPct, fmtRoute, fmtTime, plural } from "@/lib/format";
import { hasEnoughData, needMoreRequestsText } from "@/lib/stats";
import type {
  BenchmarkResponse,
  PolicyHistoryEntry,
  RouterStatusResponse,
  TelemetryResponse,
} from "@/types/neuroroute";

interface TelemetryChartsProps {
  telemetry: TelemetryResponse | null;
  policyHistory?: PolicyHistoryEntry[];
  routerStatus?: RouterStatusResponse | null;
  benchmark: BenchmarkResponse | null;
  benchmarkError?: { message: string; raw: string } | null;
  onRetryBenchmark?: () => void;
  onResetPolicy?: () => void;
  resettingPolicy?: boolean;
  policyError?: string | null;
  onTrainRouter?: () => void;
  trainingRouter?: boolean;
}

type TraceFilter = "all" | "fast" | "moderate" | "high_risk" | "escalated";

function getPolicyCategoryLabel(category: string, mode: LabelMode): string {
  if (category === "simple") return L("catSimple", mode);
  if (category === "rag_policy") return L("catRag", mode);
  if (category === "math_logic") return L("catMath", mode);
  if (category === "ambiguous") return L("catAmbiguous", mode);
  return category;
}

function StackedComparisonBar({
  label,
  neuroLabel,
  fixedLabel,
  fixedHeading = "Fixed Heavy",
  neuroPct,
  savedPct,
  enoughData,
  needMoreText,
}: {
  label: string;
  neuroLabel: string;
  fixedLabel: string;
  fixedHeading?: string;
  neuroPct: number;
  savedPct: number;
  enoughData: boolean;
  needMoreText: string;
}) {
  const neuroWidth = Math.max(4, Math.min(100, neuroPct));
  const savedWidth = Math.max(0, 100 - neuroWidth);

  return (
    <div className="space-y-2 rounded-lg border border-zinc-800/90 bg-[#09090B]/80 p-3.5">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-medium text-zinc-200">{label}</span>
        {enoughData ? (
          <span
            className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums ${
              savedPct >= 0
                ? "bg-emerald-500/15 text-emerald-300"
                : "bg-amber-500/15 text-amber-300"
            }`}
          >
            {savedPct >= 0
              ? `-${savedPct.toFixed(1)}% vs fixed`
              : `+${Math.abs(savedPct).toFixed(1)}% slower`}
          </span>
        ) : (
          <span className="rounded-full bg-zinc-800/80 px-2 py-0.5 text-[11px] text-zinc-400">
            {needMoreText}
          </span>
        )}
      </div>

      {/* Horizontal stacked bar: NeuroRoute share + Saved share */}
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-zinc-800/80">
        <div
          className="h-full bg-sky-400 transition-all duration-300"
          style={{ width: `${neuroWidth}%` }}
          title={`NeuroRoute: ${neuroLabel}`}
        />
        {savedPct > 0 && (
          <div
            className="h-full bg-emerald-500/35 transition-all duration-300"
            style={{ width: `${savedWidth}%` }}
            title="Saved vs Fixed Heavy"
          />
        )}
      </div>

      <div className="flex items-center justify-between font-mono text-[11px] tabular-nums text-zinc-400">
        <span>
          NeuroRoute: <span className="text-zinc-200">{neuroLabel}</span>
        </span>
        <span>
          {fixedHeading}: <span className="text-zinc-300">{fixedLabel}</span>
        </span>
      </div>
    </div>
  );
}

function PolicyStepSparkline({
  entries,
  currentThreshold,
}: {
  entries: PolicyHistoryEntry[];
  currentThreshold: number;
}) {
  const values = [0.75, ...entries.map((e) => e.threshold)];
  if (values[values.length - 1] !== currentThreshold) {
    values.push(currentThreshold);
  }
  const w = 100;
  const h = 22;
  const minT = 0.45;
  const maxT = 0.85;
  const toY = (t: number) =>
    h - 3 - ((Math.max(minT, Math.min(maxT, t)) - minT) / (maxT - minT)) * (h - 6);

  if (values.length === 1) {
    const y = toY(values[0]).toFixed(1);
    return (
      <svg viewBox={`0 0 ${w} ${h}`} className="mt-2 h-5 w-full" aria-hidden="true">
        <line x1="0" y1={y} x2={w} y2={y} stroke="#38bdf8" strokeWidth="1.5" />
      </svg>
    );
  }

  const pts: string[] = [];
  const stepX = w / (values.length - 1);
  values.forEach((val, idx) => {
    const x = idx * stepX;
    const y = toY(val);
    if (idx > 0) {
      pts.push(`${x.toFixed(1)},${toY(values[idx - 1]).toFixed(1)}`);
    }
    pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  });

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="mt-2 h-5 w-full" aria-hidden="true">
      <polyline
        fill="none"
        stroke={currentThreshold < 0.75 ? "#fbbf24" : "#38bdf8"}
        strokeWidth="1.5"
        points={pts.join(" ")}
      />
    </svg>
  );
}

export function TelemetryCharts({
  telemetry,
  policyHistory = [],
  routerStatus = null,
  benchmark,
  benchmarkError = null,
  onRetryBenchmark,
  onResetPolicy,
  resettingPolicy = false,
  policyError = null,
  onTrainRouter,
  trainingRouter = false,
}: TelemetryChartsProps) {
  const { viewMode } = useViewMode();
  const isSimple = viewMode === "simple";
  const [traceFilter, setTraceFilter] = useState<TraceFilter>("all");
  const [adminKeyInput, setAdminKeyInput] = useState<string>("");
  const [confirmingReset, setConfirmingReset] = useState<boolean>(false);
  const [showBenchDetails, setShowBenchDetails] = useState<boolean>(false);
  const [showDetailedStats, setShowDetailedStats] = useState<boolean>(false);

  useEffect(() => {
    setAdminKeyInput(getAdminKey());
  }, []);

  const totalRequests = telemetry?.total_requests ?? 0;
  const enoughData = hasEnoughData(totalRequests);
  const needMoreText = needMoreRequestsText(totalRequests);
  const routes = telemetry?.route_breakdown ?? {
    fast: 0,
    moderate: 0,
    high_risk: 0,
  };

  const neuroCostRatio =
    telemetry && telemetry.baseline_cost_usd > 0
      ? (telemetry.total_cost_usd / telemetry.baseline_cost_usd) * 100
      : 0;
  const neuroLatRatio = telemetry ? 100 - telemetry.latency_saved_pct : 0;

  const filteredTraces = (telemetry?.recent_traces ?? []).filter((t) => {
    if (traceFilter === "all") return true;
    if (traceFilter === "escalated") return t.escalated;
    return t.route === traceFilter;
  });

  if (isSimple && !showDetailedStats) {
    return (
      <section className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-800/90 bg-[#111113] px-4 py-3 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
        <span className="text-xs text-zinc-400">
          Session summary and recent question history
        </span>
        <button
          type="button"
          onClick={() => setShowDetailedStats(true)}
          className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 transition hover:border-zinc-500 hover:text-white"
        >
          {L("detailedStats", "simple")}
          <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </section>
    );
  }

  return (
    <section className="space-y-4 rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
            {isSimple ? "Detailed Stats" : "Executive Telemetry & Baseline Savings"}
          </h2>
          <p className="mt-0.5 inline-flex items-center gap-1.5 text-[11px] text-zinc-400">
            <span>
              {isSimple
                ? `Savings compared with ${L("biggestAi", "simple")}`
                : "Modeled savings vs. fixed heavy baseline (Pro + verifier on every query)"}
            </span>
            {!isSimple && (
              <span
                title="Baseline assumes constant 2,500 ms latency and 950 input / 420 output tokens per query."
                aria-label="Baseline assumptions"
                className="inline-flex cursor-help items-center text-zinc-400 hover:text-zinc-200"
              >
                <Info className="h-3.5 w-3.5" />
              </span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex flex-wrap gap-1.5 font-mono text-[11px] tabular-nums">
            <span className="rounded-md border border-emerald-500/25 bg-emerald-500/10 px-2 py-0.5 text-emerald-300">
              {L("routeFast", viewMode)} {routes.fast ?? 0}
            </span>
            <span className="rounded-md border border-sky-500/25 bg-sky-500/10 px-2 py-0.5 text-sky-300">
              {L("routeModerate", viewMode)} {routes.moderate ?? 0}
            </span>
            <span className="rounded-md border border-violet-500/25 bg-violet-500/10 px-2 py-0.5 text-violet-300">
              {L("routeHighRisk", viewMode)} {routes.high_risk ?? 0}
            </span>
          </div>
          {isSimple && (
            <button
              type="button"
              onClick={() => setShowDetailedStats(false)}
              className="inline-flex items-center gap-1 rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-[11px] font-medium text-zinc-300 transition hover:border-zinc-500 hover:text-white"
            >
              Hide detailed stats
              <ChevronUp className="h-3 w-3" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/80 p-3">
          <div className="text-[11px] text-zinc-400">
            {isSimple ? "Questions asked" : "Requests"}
          </div>
          <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-zinc-100">
            {totalRequests}
          </div>
        </div>
        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/80 p-3">
          <div className="text-[11px] text-zinc-400">
            {isSimple ? "Avg Time" : "Avg Latency"}
          </div>
          <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-sky-300">
            {fmtTime(telemetry?.avg_latency_ms ?? 0, viewMode)}
          </div>
        </div>
        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/80 p-3">
          <div className="text-[11px] text-zinc-400">
            {isSimple ? "Saved vs. stronger model" : "Cost Saved"}
          </div>
          {!enoughData ? (
            <div className="mt-1 text-xs text-zinc-400">{needMoreText}</div>
          ) : (
            <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-emerald-300">
              {isSimple
                ? fmtPct(telemetry?.cost_saved_pct ?? 0)
                : `${(telemetry?.cost_saved_pct ?? 0).toFixed(1)}%`}
            </div>
          )}
        </div>
        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/80 p-3">
          <div className="text-[11px] text-zinc-400">
            {isSimple ? "Time Saved" : "Latency Saved"}
          </div>
          {!enoughData ? (
            <div className="mt-1 text-xs text-zinc-400">{needMoreText}</div>
          ) : (
            <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-emerald-300">
              {isSimple
                ? fmtPct(telemetry?.latency_saved_pct ?? 0)
                : `${(telemetry?.latency_saved_pct ?? 0).toFixed(1)}%`}
            </div>
          )}
        </div>
        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/80 p-3">
          <div className="text-[11px] text-zinc-400">
            {L("escalationRate", viewMode)}
          </div>
          {!enoughData ? (
            <div className="mt-1 text-xs text-zinc-400">{needMoreText}</div>
          ) : (
            <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-amber-300">
              {isSimple
                ? fmtPct(telemetry?.escalation_rate ?? 0)
                : `${(telemetry?.escalation_rate ?? 0).toFixed(1)}%`}
            </div>
          )}
        </div>
      </div>

      {/* Stacked Comparison Bars */}
      {totalRequests > 0 && telemetry && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <StackedComparisonBar
            label="Cumulative Cost"
            neuroLabel={fmtMoney(telemetry.total_cost_usd, viewMode)}
            fixedLabel={fmtMoney(telemetry.baseline_cost_usd, viewMode)}
            fixedHeading={isSimple ? "Stronger model" : "Fixed Heavy"}
            neuroPct={neuroCostRatio}
            savedPct={telemetry.cost_saved_pct}
            enoughData={enoughData}
            needMoreText={needMoreText}
          />
          <StackedComparisonBar
            label={isSimple ? "Average Time" : "Average Latency"}
            neuroLabel={fmtTime(telemetry.avg_latency_ms, viewMode)}
            fixedLabel={fmtTime(2500, viewMode)}
            fixedHeading={isSimple ? "Stronger model" : "Fixed Heavy"}
            neuroPct={neuroLatRatio}
            savedPct={telemetry.latency_saved_pct}
            enoughData={enoughData}
            needMoreText={needMoreText}
          />
        </div>
      )}

      {/* What the system has learned (Simple View) */}
      {isSimple && (telemetry?.learned_policies?.length ?? 0) > 0 && (
        <div className="rounded-lg border border-zinc-800/90 bg-[#09090B]/80 p-3.5">
          <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-zinc-300">
            {L("learnedTitle", "simple")}
          </h3>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {(telemetry?.learned_policies ?? []).map((p) => {
              const sentence =
                p.total_runs === 0
                  ? "No questions of this type yet."
                  : p.dynamic_threshold < 0.75
                    ? `Learned: ${p.escalations} of ${p.total_runs} needed a second opinion, so these now go straight to careful analysis.`
                    : `Working normally: ${p.total_runs} ${plural(p.total_runs, "question", "questions")}, ${p.escalations} needed a second opinion.`;
              return (
                <div
                  key={p.category}
                  className="rounded-md border border-zinc-800/80 bg-[#111113] p-2.5 text-xs"
                >
                  <div className="font-semibold text-zinc-200">
                    {getPolicyCategoryLabel(p.category, "simple")}
                  </div>
                  <p className="mt-1 text-[11px] text-zinc-400">{sentence}</p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Policy Adaptation Matrix & Learned Router (Engineer View) */}
      {!isSimple && (
      <>
      <div className="rounded-lg border border-zinc-800/90 bg-[#09090B]/80 p-3.5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
              Policy Adaptation Matrix
            </h3>
            <p className="text-[11px] text-zinc-400">
              Two-way EMA threshold (0.45–0.85) over last 20 events (min 5): &gt; 25% lowers 0.05, &lt; 10% raises 0.05
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 font-mono text-[11px] tabular-nums text-emerald-300">
              cache hits: {telemetry?.cache_hits ?? 0}
            </span>
            {onResetPolicy && (
              <>
                <input
                  type="password"
                  value={adminKeyInput}
                  onChange={(e) => {
                    setAdminKeyInput(e.target.value);
                    setAdminKey(e.target.value);
                  }}
                  placeholder="Admin key (optional)"
                  aria-label="Admin API key"
                  className="w-32 rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-200 placeholder-zinc-600 focus:border-zinc-500 focus:outline-none"
                />
                {confirmingReset ? (
                  <div className="inline-flex flex-wrap items-center gap-1.5 rounded-md border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-[11px] text-amber-200">
                    <span>Reset all learned thresholds to 0.75?</span>
                    <button
                      type="button"
                      onClick={() => {
                        setConfirmingReset(false);
                        onResetPolicy();
                      }}
                      disabled={resettingPolicy}
                      className="rounded border border-amber-500/50 bg-amber-500/20 px-2 py-0.5 font-medium text-amber-100 hover:bg-amber-500/30 disabled:opacity-50"
                    >
                      Confirm
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmingReset(false)}
                      className="rounded border border-zinc-700 bg-zinc-900 px-2 py-0.5 text-zinc-300 hover:border-zinc-500"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmingReset(true)}
                    disabled={resettingPolicy}
                    className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-[11px] font-medium text-zinc-200 transition hover:border-zinc-500 hover:bg-zinc-800 disabled:opacity-50"
                  >
                    <RotateCcw className="h-3 w-3" />
                    {resettingPolicy ? "Resetting…" : "Reset Policy"}
                  </button>
                )}
              </>
            )}
          </div>
        </div>

        {policyError && (
          <div className="mb-3 rounded-md border border-rose-500/35 bg-rose-500/10 px-2.5 py-1.5 text-[11px] text-rose-300">
            {policyError}
          </div>
        )}

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {(telemetry?.learned_policies ?? []).map((p) => {
            const adapted = p.dynamic_threshold < 0.75;
            const catHistory = policyHistory.filter(
              (h) => h.category === p.category
            );
            return (
              <div
                key={p.category}
                className={`rounded-md border p-2.5 text-xs ${
                  adapted
                    ? "border-amber-500/40 bg-amber-500/[0.06]"
                    : "border-zinc-800/80 bg-[#111113]"
                }`}
              >
                <div className="flex items-center justify-between font-mono text-[11px]">
                  <span className="font-semibold text-zinc-200">
                    {p.category}
                  </span>
                  <span
                    className={`tabular-nums ${
                      adapted ? "text-amber-300" : "text-zinc-300"
                    }`}
                  >
                    {p.dynamic_threshold.toFixed(2)}
                  </span>
                </div>
                <PolicyStepSparkline
                  entries={catHistory}
                  currentThreshold={p.dynamic_threshold}
                />
                <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] tabular-nums text-zinc-400">
                  <span>{p.total_runs} {plural(p.total_runs, "run", "runs")}</span>
                  <span>
                    {(p.escalation_rate * 100).toFixed(0)}% esc ({p.escalations})
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between font-mono text-[10px] tabular-nums text-zinc-400">
                  <span>User accuracy</span>
                  <span className="text-zinc-300">
                    {p.user_accuracy !== null && p.user_accuracy !== undefined
                      ? `${(p.user_accuracy * 100).toFixed(0)}% (${p.correct_count ?? 0}/${p.rated_count ?? 0})`
                      : "—"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Learned Router Card */}
      <div className="rounded-lg border border-zinc-800/90 bg-[#09090B]/80 p-3.5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
              Router (LogisticRegression)
            </h3>
            <p className="font-mono text-[11px] tabular-nums text-zinc-400">
              version: {routerStatus?.version ?? "none"} · samples:{" "}
              {routerStatus?.samples ?? 0} · CV accuracy:{" "}
              {((routerStatus?.accuracy_cv ?? 0) * 100).toFixed(1)}%
            </p>
          </div>
          {onTrainRouter && (
            <button
              type="button"
              onClick={onTrainRouter}
              disabled={trainingRouter}
              className="rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-[11px] font-medium text-zinc-200 transition hover:border-zinc-500 hover:bg-zinc-800 disabled:opacity-50"
            >
              {trainingRouter ? "Training…" : "Train Router"}
            </button>
          )}
        </div>

        <div className="overflow-x-auto rounded border border-zinc-800/80">
          <table className="w-full text-left font-mono text-[11px] tabular-nums">
            <thead className="bg-zinc-900 text-zinc-400">
              <tr>
                <th className="px-2.5 py-1.5 font-medium">Actual \ Pred</th>
                {(routerStatus?.labels ?? ["fast", "moderate", "high_risk"]).map(
                  (lbl) => (
                    <th key={lbl} className="px-2.5 py-1.5 font-medium">
                      {lbl}
                    </th>
                  )
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60">
              {(routerStatus?.labels ?? ["fast", "moderate", "high_risk"]).map(
                (lbl, rIdx) => (
                  <tr key={lbl}>
                    <td className="px-2.5 py-1.5 font-semibold text-zinc-300">
                      {lbl}
                    </td>
                    {(
                      routerStatus?.confusion_matrix?.[rIdx] ?? [0, 0, 0]
                    ).map((val, cIdx) => (
                      <td
                        key={cIdx}
                        className={`px-2.5 py-1.5 ${
                          rIdx === cIdx && val > 0
                            ? "text-emerald-300"
                            : "text-zinc-400"
                        }`}
                      >
                        {val}
                      </td>
                    ))}
                  </tr>
                )
              )}
            </tbody>
          </table>
        </div>
      </div>
      </>
      )}

      {/* Benchmark Error Banner (preserves previous benchmark result) */}
      {benchmarkError && (
        <div
          role="alert"
          aria-live="polite"
          className="space-y-2 rounded-lg border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-300"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{benchmarkError.message}</span>
            <div className="flex items-center gap-2">
              {benchmarkError.raw &&
                benchmarkError.raw !== benchmarkError.message && (
                  <button
                    type="button"
                    onClick={() => setShowBenchDetails((prev) => !prev)}
                    className="text-[11px] underline decoration-rose-400/60 underline-offset-2 hover:text-rose-200"
                  >
                    {showBenchDetails ? "Hide details" : "Details"}
                  </button>
                )}
              {onRetryBenchmark && (
                <button
                  type="button"
                  onClick={onRetryBenchmark}
                  className="rounded border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 text-[11px] font-medium text-rose-200 hover:bg-rose-500/25"
                >
                  Retry
                </button>
              )}
            </div>
          </div>
          {showBenchDetails && (
            <pre className="overflow-x-auto rounded border border-rose-500/25 bg-[#09090B] p-2 font-mono text-[11px] text-rose-200/90">
              {benchmarkError.raw}
            </pre>
          )}
        </div>
      )}

      {/* Benchmark Suite Results (Engineer View) */}
      {!isSimple && benchmark && (
        <div className="space-y-3 rounded-lg border border-sky-500/30 bg-[#09090B]/90 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-sky-300">
                {benchmark.total_queries}-Query{" "}
                {benchmark.measured
                  ? "Measured A/B Benchmark (vs Forced Heavy)"
                  : "Modeled Benchmark (vs Fixed Heavy)"}{" "}
                · {benchmark.execution_mode}
              </h3>
              <p className="font-mono text-[11px] tabular-nums text-zinc-400">
                {benchmark.neuroroute_avg_latency_ms.toFixed(1)} ms vs{" "}
                {benchmark.fixed_avg_latency_ms.toFixed(1)} ms{" "}
                {benchmark.measured ? "forced heavy" : "modeled"} · $
                {benchmark.neuroroute_total_cost_usd.toFixed(6)} vs $
                {benchmark.fixed_total_cost_usd.toFixed(6)}
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5 font-mono text-[11px] tabular-nums">
              {benchmark.accuracy_pct !== undefined && (
                <span className="rounded bg-sky-500/15 px-2.5 py-1 text-sky-300">
                  {benchmark.accuracy_pct.toFixed(1)}% accuracy
                </span>
              )}
              {benchmark.measured &&
                benchmark.answer_agreement_pct !== null &&
                benchmark.answer_agreement_pct !== undefined && (
                  <span className="rounded bg-violet-500/15 px-2.5 py-1 text-violet-300">
                    {benchmark.answer_agreement_pct.toFixed(1)}% A/B agreement
                  </span>
                )}
              <span
                title={
                  benchmark.latency_saved_pct < 0
                    ? "Escalation trades latency for accuracy."
                    : undefined
                }
                className={`rounded px-2.5 py-1 ${
                  benchmark.latency_saved_pct >= 0
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                {benchmark.latency_saved_pct >= 0
                  ? `-${benchmark.latency_saved_pct.toFixed(1)}% latency`
                  : `+${Math.abs(benchmark.latency_saved_pct).toFixed(1)}% slower`}
              </span>
              <span
                className={`rounded px-2.5 py-1 ${
                  benchmark.cost_saved_pct >= 0
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                {benchmark.cost_saved_pct >= 0
                  ? `-${benchmark.cost_saved_pct.toFixed(1)}% cost`
                  : `+${Math.abs(benchmark.cost_saved_pct).toFixed(1)}% cost`}
              </span>
            </div>
          </div>

          {/* Category Summary Row */}
          {(() => {
            const catMap = new Map<string, { passed: number; total: number }>();
            for (const item of benchmark.results) {
              const cur = catMap.get(item.category) ?? { passed: 0, total: 0 };
              cur.total += 1;
              if (item.passed !== false) cur.passed += 1;
              catMap.set(item.category, cur);
            }
            return (
              <div className="flex flex-wrap gap-1.5 font-mono text-[11px] tabular-nums">
                {Array.from(catMap.entries()).map(([cat, stats]) => {
                  const hasFail = stats.passed < stats.total;
                  return (
                    <span
                      key={cat}
                      className={`rounded-md border px-2 py-0.5 ${
                        hasFail
                          ? "border-rose-500/45 bg-rose-500/15 text-rose-300"
                          : "border-zinc-800 bg-zinc-900 text-zinc-300"
                      }`}
                    >
                      {cat} {stats.passed}/{stats.total}
                    </span>
                  );
                })}
              </div>
            );
          })()}

          <div className="overflow-x-auto rounded-md border border-zinc-800/80">
            <table className="w-full text-left text-[11px]">
              <thead className="bg-zinc-900 text-zinc-400">
                <tr>
                  <th className="px-2.5 py-1.5 font-medium">Category</th>
                  <th className="px-2.5 py-1.5 font-medium">Query</th>
                  <th className="px-2.5 py-1.5 font-medium">Initial → Final Route</th>
                  <th className="px-2.5 py-1.5 font-medium">Check</th>
                  <th className="px-2.5 py-1.5 font-medium">Latency</th>
                  <th className="px-2.5 py-1.5 font-medium">Saved</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60 tabular-nums">
                {benchmark.results.map((item, idx) => {
                  const failed = item.passed === false;
                  return (
                    <tr
                      key={idx}
                      className={`hover:bg-zinc-900/60 ${
                        failed ? "border-l-2 border-l-rose-500" : ""
                      }`}
                    >
                      <td className="px-2.5 py-1.5 font-mono text-zinc-400">
                        {item.category}
                      </td>
                      <td className="max-w-xs truncate px-2.5 py-1.5 text-zinc-200">
                        {item.query}
                      </td>
                      <td className="px-2.5 py-1.5 font-mono">
                        <span
                          className={
                            item.escalated ? "text-amber-300" : "text-sky-300"
                          }
                        >
                          {item.initial_route} → {item.route}
                        </span>
                      </td>
                      <td className="px-2.5 py-1.5 font-mono">
                        <span
                          title={item.check_detail || undefined}
                          className={
                            failed ? "text-rose-300" : "text-emerald-300"
                          }
                        >
                          {failed ? "FAIL" : "PASS"}
                        </span>
                      </td>
                      <td
                        title={
                          item.latency_saved_pct < 0
                            ? "Escalation trades latency for accuracy."
                            : undefined
                        }
                        className={`px-2.5 py-1.5 font-mono ${
                          item.latency_saved_pct < 0
                            ? "text-amber-300"
                            : "text-emerald-300"
                        }`}
                      >
                        {item.neuroroute_latency_ms.toFixed(0)} ms
                        {item.latency_saved_pct < 0
                          ? ` (+${Math.abs(item.latency_saved_pct).toFixed(0)}% slower)`
                          : ""}
                      </td>
                      <td
                        className={`px-2.5 py-1.5 font-mono ${
                          item.cost_saved_pct >= 0
                            ? "text-emerald-300"
                            : "text-amber-300"
                        }`}
                      >
                        {item.cost_saved_pct >= 0
                          ? `${item.cost_saved_pct.toFixed(1)}%`
                          : `+${Math.abs(item.cost_saved_pct).toFixed(1)}%`}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-zinc-400">
            Benchmark runs are isolated: no cache, no policy learning, and not added to Recent Traces.
          </p>
        </div>
      )}

      {/* Your Recent Questions (Simple View) */}
      {isSimple && telemetry && telemetry.recent_traces.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            {L("tracesTitle", "simple")} ({telemetry.recent_traces.length})
          </h3>
          <div className="max-h-48 overflow-auto rounded-lg border border-zinc-800/80">
            <table className="w-full text-left text-[11px]">
              <thead className="sticky top-0 bg-zinc-900 text-zinc-400">
                <tr>
                  <th className="px-2.5 py-1.5 font-medium">Question</th>
                  <th className="px-2.5 py-1.5 font-medium">Route</th>
                  <th className="px-2.5 py-1.5 font-medium">How sure</th>
                  <th className="px-2.5 py-1.5 font-medium">Time</th>
                  <th className="px-2.5 py-1.5 font-medium">Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60 tabular-nums">
                {telemetry.recent_traces.map((t) => (
                  <tr key={t.id} className="hover:bg-zinc-900/50">
                    <td className="max-w-xs truncate px-2.5 py-1.5 text-zinc-200">
                      {t.query}
                    </td>
                    <td className="px-2.5 py-1.5">
                      <span
                        className={
                          t.cache_hit
                            ? "text-emerald-300"
                            : t.escalated
                              ? "text-amber-300"
                              : t.route === "high_risk"
                                ? "text-violet-300"
                                : t.route === "moderate"
                                  ? "text-sky-300"
                                  : "text-emerald-300"
                        }
                      >
                        {fmtRoute(t.route, "simple")}
                      </span>
                    </td>
                    <td className="px-2.5 py-1.5 text-zinc-300">
                      {fmtConfidence(t.confidence, "simple")}
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-zinc-300">
                      {t.cache_hit ? "Instant" : fmtTime(t.total_latency_ms, "simple")}
                    </td>
                    <td
                      title={`$${t.total_cost_usd.toFixed(6)} USD`}
                      className="px-2.5 py-1.5 font-mono text-emerald-300"
                    >
                      {fmtMoney(t.total_cost_usd, "simple")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Filterable Recent Traces (Engineer View) */}
      {!isSimple && telemetry && telemetry.recent_traces.length > 0 && (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Recent Traces ({filteredTraces.length})
            </h3>
            <div className="flex flex-wrap gap-1 text-[11px]">
              {(
                [
                  ["all", "All"],
                  ["fast", "Fast"],
                  ["moderate", "Moderate"],
                  ["high_risk", "High-Risk"],
                  ["escalated", "Escalated"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setTraceFilter(key)}
                  className={`rounded-md px-2 py-0.5 font-medium transition ${
                    traceFilter === key
                      ? "bg-zinc-200 text-zinc-950"
                      : "border border-zinc-800 bg-zinc-900/70 text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {/* Mobile Trace Cards (< sm) */}
          <div className="space-y-2 sm:hidden">
            {filteredTraces.map((t) => (
              <div
                key={t.id}
                className="space-y-1.5 rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-2.5 text-xs"
              >
                <div className="line-clamp-2 text-zinc-200">{t.query}</div>
                <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] tabular-nums">
                  <span
                    className={
                      t.cache_hit
                        ? "text-emerald-300"
                        : t.escalated
                          ? "text-amber-300"
                          : t.route === "high_risk"
                            ? "text-violet-300"
                            : t.route === "moderate"
                              ? "text-sky-300"
                              : "text-emerald-300"
                    }
                  >
                    {t.route}
                    {t.cache_hit ? " (cache)" : t.escalated ? " (esc)" : ""}
                  </span>
                  <div className="flex items-center gap-2 text-zinc-400">
                    <span>{t.confidence.toFixed(2)}</span>
                    <span>·</span>
                    <span>{t.total_latency_ms.toFixed(1)}ms</span>
                    <span>·</span>
                    <span className="text-emerald-300">
                      ${t.total_cost_usd.toFixed(6)}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="hidden max-h-48 overflow-auto rounded-lg border border-zinc-800/80 sm:block">
            <table className="w-full text-left text-[11px]">
              <thead className="sticky top-0 bg-zinc-900 text-zinc-400">
                <tr>
                  <th className="px-2.5 py-1.5 font-medium">Query</th>
                  <th className="px-2.5 py-1.5 font-medium">Route</th>
                  <th className="px-2.5 py-1.5 font-medium">Conf</th>
                  <th className="px-2.5 py-1.5 font-medium">Latency</th>
                  <th className="px-2.5 py-1.5 font-medium">Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60 tabular-nums">
                {filteredTraces.map((t) => (
                  <tr key={t.id} className="hover:bg-zinc-900/50">
                    <td className="max-w-xs truncate px-2.5 py-1.5 text-zinc-200">
                      {t.query}
                    </td>
                    <td className="px-2.5 py-1.5 font-mono">
                      <span
                        className={
                          t.cache_hit
                            ? "text-emerald-300"
                            : t.escalated
                              ? "text-amber-300"
                              : t.route === "high_risk"
                                ? "text-violet-300"
                                : t.route === "moderate"
                                  ? "text-sky-300"
                                  : "text-emerald-300"
                        }
                      >
                        {t.route}
                        {t.cache_hit ? " (cache)" : t.escalated ? " (esc)" : ""}
                      </span>
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-zinc-300">
                      {t.confidence.toFixed(2)}
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-zinc-300">
                      {t.total_latency_ms.toFixed(1)} ms
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-emerald-300">
                      ${t.total_cost_usd.toFixed(6)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
