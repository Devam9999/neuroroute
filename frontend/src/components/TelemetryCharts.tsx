"use client";

import type { BenchmarkResponse, TelemetryResponse } from "@/types/neuroroute";

interface TelemetryChartsProps {
  telemetry: TelemetryResponse | null;
  benchmark: BenchmarkResponse | null;
  onResetPolicy?: () => void;
  resettingPolicy?: boolean;
}

function ComparisonBar({
  label,
  neuroLabel,
  fixedLabel,
  neuroPct,
  savedPct,
}: {
  label: string;
  neuroLabel: string;
  fixedLabel: string;
  neuroPct: number;
  savedPct: number;
}) {
  const clamped = Math.max(4, Math.min(100, neuroPct));
  return (
    <div className="space-y-2 rounded-lg border border-slate-800 bg-slate-950/60 p-3">
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold text-slate-200">{label}</span>
        <span
          className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-semibold ${
            savedPct >= 0
              ? "bg-emerald-500/15 text-emerald-300"
              : "bg-amber-500/15 text-amber-300"
          }`}
        >
          {savedPct >= 0
            ? `${savedPct.toFixed(1)}% saved`
            : `${Math.abs(savedPct).toFixed(1)}% slower (verified)`}
        </span>
      </div>
      <div className="space-y-1.5 text-[11px]">
        <div>
          <div className="mb-1 flex justify-between text-slate-300">
            <span>NeuroRoute</span>
            <span className="font-mono">{neuroLabel}</span>
          </div>
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-full rounded-full bg-cyan-400 transition-all"
              style={{ width: `${clamped}%` }}
            />
          </div>
        </div>
        <div>
          <div className="mb-1 flex justify-between text-slate-400">
            <span>Fixed Heavy Baseline</span>
            <span className="font-mono">{fixedLabel}</span>
          </div>
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div className="h-full w-full rounded-full bg-slate-600" />
          </div>
        </div>
      </div>
    </div>
  );
}

export function TelemetryCharts({
  telemetry,
  benchmark,
  onResetPolicy,
  resettingPolicy = false,
}: TelemetryChartsProps) {
  const totalRequests = telemetry?.total_requests ?? 0;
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

  return (
    <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Telemetry &amp; Fixed-Heavy Baseline Savings
          </h2>
          <p className="mt-0.5 text-[11px] text-slate-400">
            Note: Individual <span className="font-mono text-amber-300">high_risk</span> queries can show negative latency savings (slower than a single heavy baseline because they run sandbox + deep reasoning + verification for higher reliability), while overall mixed-workload routing saves latency and cost.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-emerald-300">
            fast: {routes.fast ?? 0}
          </span>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-cyan-300">
            moderate: {routes.moderate ?? 0}
          </span>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-amber-300">
            high_risk: {routes.high_risk ?? 0}
          </span>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Total Requests</div>
          <div className="mt-1 font-mono text-lg font-semibold text-slate-100">
            {totalRequests}
          </div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Avg Latency</div>
          <div className="mt-1 font-mono text-lg font-semibold text-cyan-300">
            {(telemetry?.avg_latency_ms ?? 0).toFixed(1)} ms
          </div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Cost Saved</div>
          <div className="mt-1 font-mono text-lg font-semibold text-emerald-300">
            {(telemetry?.cost_saved_pct ?? 0).toFixed(1)}%
          </div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Latency Saved</div>
          <div className="mt-1 font-mono text-lg font-semibold text-emerald-300">
            {(telemetry?.latency_saved_pct ?? 0).toFixed(1)}%
          </div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <div className="text-[11px] text-slate-400">Escalation Rate</div>
          <div className="mt-1 font-mono text-lg font-semibold text-amber-300">
            {(telemetry?.escalation_rate ?? 0).toFixed(1)}%
          </div>
        </div>
      </div>

      {/* Telemetry Progress-Bar Comparisons */}
      {totalRequests > 0 && telemetry && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <ComparisonBar
            label="Cumulative Inference Cost"
            neuroLabel={`$${telemetry.total_cost_usd.toFixed(6)}`}
            fixedLabel={`$${telemetry.baseline_cost_usd.toFixed(6)}`}
            neuroPct={neuroCostRatio}
            savedPct={telemetry.cost_saved_pct}
          />
          <ComparisonBar
            label="Latency vs Fixed Heavy"
            neuroLabel={`${telemetry.avg_latency_ms.toFixed(1)} ms avg`}
            fixedLabel="2500.0 ms fixed"
            neuroPct={neuroLatRatio}
            savedPct={telemetry.latency_saved_pct}
          />
        </div>
      )}

      {/* Self-Optimizing Policy & Cache Card */}
      <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Self-Optimizing Policy &amp; Cache
            </h3>
            <p className="text-[11px] text-slate-400">
              Auto-lowers threshold by 0.10 (floor 0.45) when runs ≥ 3 &amp; escalation &gt; 25%
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded bg-cyan-500/15 px-2.5 py-1 font-mono text-cyan-300">
              cache hits: {telemetry?.cache_hits ?? 0}
            </span>
            {benchmark?.accuracy_pct !== undefined && (
              <span className="rounded bg-emerald-500/15 px-2.5 py-1 font-mono text-emerald-300">
                benchmark accuracy: {benchmark.accuracy_pct.toFixed(1)}%
              </span>
            )}
            {onResetPolicy && (
              <button
                type="button"
                onClick={onResetPolicy}
                disabled={resettingPolicy}
                className="rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:border-cyan-500/60 hover:bg-slate-700 disabled:opacity-50"
              >
                {resettingPolicy ? "Resetting…" : "Reset Learned Policy"}
              </button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {(telemetry?.learned_policies ?? []).map((p) => {
            const adapted = p.dynamic_threshold < 0.75;
            return (
              <div
                key={p.category}
                className={`rounded border p-2 text-[11px] ${
                  adapted
                    ? "border-amber-500/40 bg-amber-500/10"
                    : "border-slate-800 bg-slate-900/60"
                }`}
              >
                <div className="flex items-center justify-between font-mono">
                  <span className="font-semibold text-slate-200">
                    {p.category}
                  </span>
                  <span
                    className={adapted ? "text-amber-300" : "text-cyan-300"}
                  >
                    t={p.dynamic_threshold.toFixed(2)}
                  </span>
                </div>
                <div className="mt-1 text-slate-400">
                  {p.total_runs} runs · {p.escalations} esc
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 15-Query Benchmark Suite Results */}
      {benchmark && (
        <div className="space-y-3 rounded-lg border border-cyan-500/30 bg-slate-950/80 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
                15-Query Mixed Benchmark Results ({benchmark.execution_mode})
              </h3>
              <p className="text-[11px] text-slate-400">
                Avg Latency: {benchmark.neuroroute_avg_latency_ms.toFixed(1)} ms vs{" "}
                {benchmark.fixed_avg_latency_ms.toFixed(1)} ms fixed · Total Cost: $
                {benchmark.neuroroute_total_cost_usd.toFixed(6)} vs $
                {benchmark.fixed_total_cost_usd.toFixed(6)}
              </p>
            </div>
            <div className="flex gap-2 font-mono text-xs">
              {benchmark.accuracy_pct !== undefined && (
                <span className="rounded bg-cyan-500/15 px-2.5 py-1 text-cyan-300">
                  {benchmark.accuracy_pct.toFixed(1)}% accuracy
                </span>
              )}
              <span className="rounded bg-emerald-500/15 px-2.5 py-1 text-emerald-300">
                -{benchmark.latency_saved_pct.toFixed(1)}% latency
              </span>
              <span className="rounded bg-emerald-500/15 px-2.5 py-1 text-emerald-300">
                -{benchmark.cost_saved_pct.toFixed(1)}% cost
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <ComparisonBar
              label="Benchmark Cost (15 Queries)"
              neuroLabel={`$${benchmark.neuroroute_total_cost_usd.toFixed(6)}`}
              fixedLabel={`$${benchmark.fixed_total_cost_usd.toFixed(6)}`}
              neuroPct={
                benchmark.fixed_total_cost_usd > 0
                  ? (benchmark.neuroroute_total_cost_usd /
                      benchmark.fixed_total_cost_usd) *
                    100
                  : 0
              }
              savedPct={benchmark.cost_saved_pct}
            />
            <ComparisonBar
              label="Benchmark Avg Latency"
              neuroLabel={`${benchmark.neuroroute_avg_latency_ms.toFixed(1)} ms`}
              fixedLabel={`${benchmark.fixed_avg_latency_ms.toFixed(1)} ms`}
              neuroPct={
                benchmark.fixed_avg_latency_ms > 0
                  ? (benchmark.neuroroute_avg_latency_ms /
                      benchmark.fixed_avg_latency_ms) *
                    100
                  : 0
              }
              savedPct={benchmark.latency_saved_pct}
            />
          </div>

          <div className="max-h-56 overflow-auto rounded border border-slate-800">
            <table className="w-full text-left text-[11px]">
              <thead className="sticky top-0 bg-slate-900 text-slate-400">
                <tr>
                  <th className="px-2.5 py-1.5">Category</th>
                  <th className="px-2.5 py-1.5">Query</th>
                  <th className="px-2.5 py-1.5">Route</th>
                  <th className="px-2.5 py-1.5">Conf</th>
                  <th className="px-2.5 py-1.5">Latency</th>
                  <th className="px-2.5 py-1.5">Cost Saved</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {benchmark.results.map((item, idx) => (
                  <tr key={idx} className="hover:bg-slate-900/50">
                    <td className="px-2.5 py-1.5 font-mono text-slate-300">
                      {item.category}
                    </td>
                    <td className="max-w-xs truncate px-2.5 py-1.5 text-slate-200">
                      {item.query}
                    </td>
                    <td className="px-2.5 py-1.5 font-mono">
                      <span
                        className={
                          item.escalated ? "text-amber-300" : "text-cyan-300"
                        }
                      >
                        {item.escalated
                          ? `${item.initial_route}→${item.route}`
                          : item.route}
                      </span>
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-slate-300">
                      {item.confidence.toFixed(2)}
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-slate-300">
                      {item.neuroroute_latency_ms.toFixed(0)} ms
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-emerald-300">
                      {item.cost_saved_pct.toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Recent Traces */}
      {telemetry && telemetry.recent_traces.length > 0 && (
        <div className="space-y-1.5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Recent Persisted Traces ({telemetry.recent_traces.length})
          </h3>
          <div className="max-h-44 overflow-auto rounded-lg border border-slate-800">
            <table className="w-full text-left text-[11px]">
              <thead className="sticky top-0 bg-slate-900 text-slate-400">
                <tr>
                  <th className="px-2.5 py-1.5">Query</th>
                  <th className="px-2.5 py-1.5">Route</th>
                  <th className="px-2.5 py-1.5">Conf</th>
                  <th className="px-2.5 py-1.5">Latency</th>
                  <th className="px-2.5 py-1.5">Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {telemetry.recent_traces.map((t) => (
                  <tr key={t.id} className="hover:bg-slate-900/50">
                    <td className="max-w-xs truncate px-2.5 py-1.5 text-slate-200">
                      {t.query}
                    </td>
                    <td className="px-2.5 py-1.5 font-mono">
                      <span
                        className={
                          t.escalated ? "text-amber-300" : "text-cyan-300"
                        }
                      >
                        {t.route}
                        {t.escalated ? " (esc)" : ""}
                      </span>
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-slate-300">
                      {t.confidence.toFixed(2)}
                    </td>
                    <td className="px-2.5 py-1.5 font-mono text-slate-300">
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
