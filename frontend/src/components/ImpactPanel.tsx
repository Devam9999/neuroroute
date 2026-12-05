"use client";

import { useState } from "react";
import { Clock, Leaf, Sparkles, Wallet } from "lucide-react";
import { USD_TO_INR } from "@/content/explain";
import type { BenchmarkResponse, TelemetryResponse } from "@/types/neuroroute";

interface ImpactPanelProps {
  telemetry: TelemetryResponse | null;
  benchmark: BenchmarkResponse | null;
}

const VOLUME_PRESETS = [
  { label: "10,000 / day", value: 10_000 },
  { label: "100,000 / day", value: 100_000 },
  { label: "1,000,000 / day", value: 1_000_000 },
] as const;

export function ImpactPanel({ telemetry, benchmark }: ImpactPanelProps) {
  const [dailyVolume, setDailyVolume] = useState<number>(100_000);

  const hasSession = Boolean(telemetry && telemetry.total_requests > 0);
  const hasBenchmark = Boolean(benchmark && benchmark.total_queries > 0);

  let sourceLabel = "Based on benchmark average";
  let avgCostSavedUsd = 0.0022;
  let costSavedPct = 76;
  let avgLatencySavedMs = 1500;

  if (hasSession && telemetry) {
    sourceLabel = "Based on your session";
    avgCostSavedUsd = Math.max(
      0,
      (telemetry.baseline_cost_usd - telemetry.total_cost_usd) /
        telemetry.total_requests
    );
    costSavedPct = telemetry.cost_saved_pct;
    avgLatencySavedMs = Math.max(0, 2500 * (telemetry.latency_saved_pct / 100));
  } else if (hasBenchmark && benchmark) {
    sourceLabel = "Based on benchmark average";
    avgCostSavedUsd = Math.max(
      0,
      (benchmark.fixed_total_cost_usd - benchmark.neuroroute_total_cost_usd) /
        benchmark.total_queries
    );
    costSavedPct = benchmark.cost_saved_pct;
    avgLatencySavedMs = Math.max(
      0,
      benchmark.fixed_avg_latency_ms - benchmark.neuroroute_avg_latency_ms
    );
  }

  const monthlyQueries = dailyVolume * 30;
  const monthlyUsd = avgCostSavedUsd * monthlyQueries;
  const monthlyInr = monthlyUsd * USD_TO_INR;
  const monthlyHours = (avgLatencySavedMs * monthlyQueries) / (1000 * 3600);
  const offloadFactor = Math.max(0.1, costSavedPct / 100);
  const monthlyKwh = monthlyQueries * 0.002 * offloadFactor;
  const monthlyKgCo2 = monthlyKwh * 0.4;

  const formattedInr = new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: 0,
  }).format(Math.round(monthlyInr));
  const formattedUsd = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 0,
  }).format(Math.round(monthlyUsd));
  const formattedHours = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 1,
  }).format(monthlyHours);
  const formattedKwh = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 0,
  }).format(Math.round(monthlyKwh));
  const formattedCo2 = new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 0,
  }).format(Math.round(monthlyKgCo2));

  return (
    <section className="space-y-3.5 rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-400" aria-hidden="true" />
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
              Why this matters
            </h2>
            <span className="rounded border border-zinc-800 bg-[#09090B] px-2 py-0.5 text-[10px] text-zinc-400">
              {sourceLabel}
            </span>
          </div>
          <p className="mt-1 text-xs text-zinc-300">
            Routing routine questions away from heavyweight models cuts API spend, wait time, and GPU energy at scale.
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
            Monthly API Savings
          </div>
          <div className="mt-1.5 font-mono text-base font-semibold tabular-nums text-zinc-100">
            ₹{formattedInr}{" "}
            <span className="text-xs font-normal text-zinc-400">
              (${formattedUsd})/mo
            </span>
          </div>
          <p className="mt-1 text-[11px] text-zinc-400">
            {Math.round(costSavedPct)}% saved vs. sending every query to the Heavyweight model.
          </p>
        </div>

        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] font-medium text-sky-300">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            Latency / Time Saved
          </div>
          <div className="mt-1.5 font-mono text-base font-semibold tabular-nums text-zinc-100">
            {formattedHours} hrs/mo
          </div>
          <p className="mt-1 text-[11px] text-zinc-400">
            Aggregate user wait time avoided on routine queries across {monthlyQueries.toLocaleString("en-US")} monthly requests.
          </p>
        </div>

        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3.5">
          <div className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-300">
            <Leaf className="h-3.5 w-3.5" aria-hidden="true" />
            Energy &amp; CO₂ Saved
          </div>
          <div className="mt-1.5 font-mono text-base font-semibold tabular-nums text-zinc-100">
            {formattedKwh} kWh{" "}
            <span className="text-xs font-normal text-zinc-400">
              ({formattedCo2} kg CO₂)/mo
            </span>
          </div>
          <p className="mt-1 text-[11px] text-zinc-400">
            Estimated GPU compute avoided by skipping heavyweight inference on simple prompts.
          </p>
        </div>
      </div>

      <p className="text-[11px] text-zinc-400">
        Projection assumes 30 days/month at {dailyVolume.toLocaleString("en-US")} queries/day and ~0.002 kWh (0.8 g CO₂) avoided per heavyweight query offloaded.
      </p>
    </section>
  );
}
