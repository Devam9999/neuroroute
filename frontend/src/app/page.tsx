"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Play,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import { PathwayGraph } from "@/components/PathwayGraph";
import { TelemetryCharts } from "@/components/TelemetryCharts";
import {
  fetchHealth,
  fetchTelemetry,
  resetPolicy,
  runBenchmark,
  runInference,
} from "@/lib/api";
import type {
  BenchmarkResponse,
  HealthResponse,
  InferResponse,
  TelemetryResponse,
} from "@/types/neuroroute";

const PRESETS = [
  {
    label: "Easy: 2+2",
    query: "What is 2 + 2?",
    budget: 0.5,
  },
  {
    label: "Policy RAG: Leave rules",
    query: "What is the PTO annual leave carryover limit?",
    budget: 0.5,
  },
  {
    label: "High-Risk Math: Compound ROI",
    query:
      "Calculate 10000 * (1 + 0.08) ** 5 and verify the financial compliance impact.",
    budget: 0.5,
  },
  {
    label: "Escalation Trigger: Ambiguous edge case",
    query: "Maybe it is unclear whether this edge case should escalate?",
    budget: 0.0,
  },
] as const;

export default function NeuroRouteDashboard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [query, setQuery] = useState<string>(PRESETS[0].query);
  const [budget, setBudget] = useState<number>(0.5);
  const [inferLoading, setInferLoading] = useState(false);
  const [benchLoading, setBenchLoading] = useState(false);
  const [resettingPolicy, setResettingPolicy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<InferResponse | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetryResponse | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkResponse | null>(null);

  const loadInitialData = async () => {
    try {
      const [h, t] = await Promise.all([fetchHealth(), fetchTelemetry()]);
      setHealth(h);
      setHealthError(null);
      setTelemetry(t);
    } catch (err) {
      setHealthError(
        err instanceof Error ? err.message : "Backend unreachable"
      );
    }
  };

  useEffect(() => {
    void loadInitialData();
  }, []);

  const handleInfer = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!query.trim()) return;
    setInferLoading(true);
    setError(null);
    try {
      const res = await runInference({
        query: query.trim(),
        budget_preference: budget,
      });
      setResult(res);
      const updatedTel = await fetchTelemetry();
      setTelemetry(updatedTel);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Inference failed");
    } finally {
      setInferLoading(false);
    }
  };

  const handleBenchmark = async () => {
    setBenchLoading(true);
    setError(null);
    try {
      const res = await runBenchmark();
      setBenchmark(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Benchmark failed");
    } finally {
      setBenchLoading(false);
    }
  };

  const handleResetPolicy = async () => {
    setResettingPolicy(true);
    setError(null);
    try {
      await resetPolicy();
      const updatedTel = await fetchTelemetry();
      setTelemetry(updatedTel);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Policy reset failed");
    } finally {
      setResettingPolicy(false);
    }
  };

  return (
    <main className="mx-auto max-w-6xl space-y-5 px-4 py-6">
      {/* Header */}
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/80 px-5 py-4">
        <div>
          <h1 className="text-lg font-bold tracking-tight text-slate-50 sm:text-xl">
            NeuroRoute — Self-Optimizing AI Inference
          </h1>
          <p className="text-xs text-slate-400">
            Dynamic complexity routing, confidence escalation (&lt; 0.75), and
            Fixed Heavy baseline telemetry
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          {health ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-1 font-medium text-emerald-300">
              <Activity className="h-3.5 w-3.5" />
              Backend OK · {health.mode} ({health.knowledge_docs_count} docs)
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/15 px-3 py-1 font-medium text-rose-300">
              <ShieldAlert className="h-3.5 w-3.5" />
              {healthError ? "Backend Offline" : "Checking…"}
            </span>
          )}
        </div>
      </header>

      {/* Controls */}
      <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => {
                setQuery(p.query);
                setBudget(p.budget);
              }}
              className="rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-cyan-500/60 hover:bg-slate-800"
            >
              {p.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleInfer} className="space-y-3">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            rows={2}
            placeholder="Enter a query to route dynamically..."
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
          />

          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex-1 space-y-1">
              <div className="flex justify-between text-xs text-slate-300">
                <span>Budget ↔ Accuracy Balance</span>
                <span className="font-mono text-cyan-300">
                  {budget.toFixed(2)}{" "}
                  {budget <= 0.25
                    ? "(Cost-Saver)"
                    : budget >= 0.75
                      ? "(Max-Accuracy)"
                      : "(Balanced)"}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={budget}
                onChange={(e) => setBudget(parseFloat(e.target.value))}
                className="w-full accent-cyan-400"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="submit"
                disabled={inferLoading || !query.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {inferLoading ? "Running…" : "Run Inference"}
              </button>
              <button
                type="button"
                onClick={handleBenchmark}
                disabled={benchLoading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-xs font-semibold text-slate-100 transition hover:border-cyan-500/60 hover:bg-slate-700 disabled:opacity-50"
              >
                <BarChart3 className="h-3.5 w-3.5" />
                {benchLoading ? "Benchmarking…" : "Run 15-Query Benchmark"}
              </button>
            </div>
          </div>
        </form>

        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {error}
          </div>
        )}
      </section>

      {/* Live Execution Pathway Graph */}
      <PathwayGraph result={result} loading={inferLoading} />

      {/* Answer & Savings Comparison */}
      {result && (
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/15 px-2.5 py-0.5 font-mono text-xs font-semibold text-cyan-300">
                <Zap className="h-3 w-3" />
                route: {result.route}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-800 px-2.5 py-0.5 font-mono text-xs text-slate-200">
                <Sparkles className="h-3 w-3" />
                confidence: {result.confidence.toFixed(2)}
              </span>
              <span className="rounded-full bg-slate-800 px-2.5 py-0.5 font-mono text-xs text-slate-300">
                mode: {result.execution_mode}
              </span>
              {result.cache_hit && (
                <span className="rounded-full bg-cyan-500/20 px-2.5 py-0.5 font-mono text-xs font-semibold text-cyan-300">
                  cache_hit: true
                </span>
              )}
            </div>

            <div className="flex flex-wrap gap-2 font-mono text-xs">
              <span className="rounded-full bg-emerald-500/15 px-3 py-0.5 font-semibold text-emerald-300">
                {result.baseline_comparison.cost_saved_pct.toFixed(1)}% cost
                saved (${result.total_cost_usd.toFixed(6)} vs $
                {result.baseline_comparison.fixed_heavy_cost_usd.toFixed(6)})
              </span>
              <span className="rounded-full bg-emerald-500/15 px-3 py-0.5 font-semibold text-emerald-300">
                {result.baseline_comparison.latency_saved_pct.toFixed(1)}%
                latency saved ({result.total_latency_ms.toFixed(1)} ms)
              </span>
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3.5 text-sm leading-relaxed text-slate-100 whitespace-pre-wrap">
            {result.answer}
          </div>

          {(result.rag_sources.length > 0 ||
            result.tool_outputs.length > 0 ||
            result.verifier_verdict) && (
            <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
              {result.rag_sources.length > 0 && (
                <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-3 text-xs">
                  <div className="mb-1.5 font-semibold text-cyan-300">
                    RAG Sources ({result.rag_sources.length})
                  </div>
                  <ul className="space-y-1 text-slate-300">
                    {result.rag_sources.map((src) => (
                      <li key={src.doc_id}>
                        <span className="font-mono text-slate-100">
                          {src.doc_id}
                        </span>{" "}
                        (score {src.score.toFixed(2)}): {src.snippet}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {(result.tool_outputs.length > 0 || result.verifier_verdict) && (
                <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-3 text-xs">
                  {result.tool_outputs.length > 0 && (
                    <div className="mb-2">
                      <div className="mb-1 font-semibold text-amber-300">
                        Sandboxed Tool Outputs
                      </div>
                      {result.tool_outputs.map((tool, i) => (
                        <div
                          key={i}
                          className="font-mono text-slate-200"
                        >
                          {tool.expression} = {String(tool.result)}
                        </div>
                      ))}
                    </div>
                  )}
                  {result.verifier_verdict && (
                    <div>
                      <span className="font-semibold text-emerald-300">
                        Verifier:
                      </span>{" "}
                      <span className="text-slate-300">
                        {result.verifier_verdict}
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {/* Telemetry & Benchmark Charts */}
      <TelemetryCharts
        telemetry={telemetry}
        benchmark={benchmark}
        onResetPolicy={handleResetPolicy}
        resettingPolicy={resettingPolicy}
      />
    </main>
  );
}
