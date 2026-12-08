"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  Activity,
  BarChart3,
  BookOpen,
  Braces,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Download,
  FileText,
  Info,
  Loader2,
  Play,
  RotateCw,
  Share2,
  ShieldAlert,
  Sparkles,
  Terminal,
  ThumbsDown,
  ThumbsUp,
  Upload,
  X,
  Zap,
} from "lucide-react";
import { HeroSection } from "@/components/HeroSection";
import { ImpactPanel } from "@/components/ImpactPanel";
import { HERO, L, type LabelKey } from "@/content/explain";
import { fmtConfidence, fmtMoney, fmtRoute, fmtSavingsPct, fmtTime, plural } from "@/lib/format";
import { PathwayGraph } from "@/components/PathwayGraph";
import { TelemetryCharts } from "@/components/TelemetryCharts";
import { ViewModeProvider, useViewMode } from "@/context/ViewModeContext";
import {
  ApiError,
  fetchDocs,
  fetchHealth,
  fetchPolicyHistory,
  fetchRouterStatus,
  fetchTelemetry,
  fetchTrace,
  resetPolicy,
  runBenchmark,
  runInference,
  streamInference,
  submitFeedback,
  toFriendlyError,
  trainRouter,
  uploadDoc,
} from "@/lib/api";
import type {
  BenchmarkResponse,
  DocInfo,
  HealthResponse,
  InferRequest,
  InferResponse,
  PolicyHistoryEntry,
  RoutePath,
  RouterStatusResponse,
  StepTrace,
  TelemetryResponse,
} from "@/types/neuroroute";

const PRESETS: ReadonlyArray<{
  labelKey: LabelKey;
  query: string;
  budget: number;
  liveOnly?: boolean;
}> = [
  {
    labelKey: "presetEasy",
    query: "What is the capital of France?",
    budget: 0.5,
  },
  {
    labelKey: "presetRag",
    query: "How many unused leave days can I carry over to next year?",
    budget: 0.5,
  },
  {
    labelKey: "presetMath",
    query:
      "If I invest ₹10,000 at 8% a year for 5 years, how much will I have?",
    budget: 0.5,
  },
  {
    labelKey: "presetVague",
    query:
      "Can I get a refund if I cancelled after the deadline but the product was faulty?",
    budget: 0.5,
  },
  {
    labelKey: "presetHallucination",
    query: "Who was the obscure 19th-century mayor of Zamunda?",
    budget: 0.5,
    liveOnly: true,
  },
];

const SAMPLE_JSON_SCHEMA = JSON.stringify(
  {
    type: "object",
    required: ["summary", "key_points", "risk_score"],
    properties: {
      summary: { type: "string" },
      key_points: { type: "array", items: { type: "string" } },
      risk_score: { type: "number" },
    },
  },
  null,
  2
);

function renderHighlightedJson(raw: string): React.ReactNode {
  let formatted = raw;
  try {
    formatted = JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return raw;
  }
  const tokenRe =
    /("(?:\\u[a-fA-F0-9]{4}|\\[^u]|[^\\"])*"(?:\s*:)?|\b(?:true|false|null)\b|-?\d+(?:\.\d+)?(?:[eE][+\-]?\d+)?)/g;
  const parts: React.ReactNode[] = [];
  let lastIdx = 0;
  let match: RegExpExecArray | null;
  let keyIdx = 0;
  while ((match = tokenRe.exec(formatted)) !== null) {
    if (match.index > lastIdx) {
      parts.push(formatted.slice(lastIdx, match.index));
    }
    const token = match[0];
    let cls = "text-amber-300";
    if (token.startsWith('"')) {
      cls = token.endsWith(":") ? "text-sky-300" : "text-emerald-300";
    } else if (token === "true" || token === "false" || token === "null") {
      cls = "text-violet-300";
    }
    parts.push(
      <span key={keyIdx++} className={cls}>
        {token}
      </span>
    );
    lastIdx = tokenRe.lastIndex;
  }
  if (lastIdx < formatted.length) {
    parts.push(formatted.slice(lastIdx));
  }
  return parts;
}

function buildTraceMarkdown(trace: InferResponse): string {
  const stepLines = trace.steps
    .map(
      (s, i) =>
        `${i + 1}. **${s.name}** (\`${s.node_type}\` / \`${s.tier}\` — ${s.status}) · ${s.latency_ms.toFixed(1)} ms · ${s.tokens_used} tok · $${s.cost_usd.toFixed(6)}${s.detail ? `\n   - ${s.detail}` : ""}`
    )
    .join("\n");

  return [
    `# NeuroRoute Trace Report`,
    ``,
    `- **Trace ID:** \`${trace.trace_id}\``,
    `- **Mode:** \`${trace.execution_mode}\``,
    `- **Created At:** ${trace.created_at}`,
    ``,
    `## Prompt`,
    trace.query,
    ``,
    `## Routing Decision`,
    `- **Final Route:** \`${trace.route}\` (initial: \`${trace.initial_route}\`)`,
    `- **Complexity:** ${trace.complexity.complexity_level} (${trace.complexity.complexity_score.toFixed(2)})`,
    `- **Confidence:** ${trace.confidence.toFixed(2)} (${trace.confidence_method || "heuristic"})`,
    `- **Escalated:** ${trace.escalated ? `Yes (${trace.escalation_reason || "threshold"})` : "No"}`,
    ``,
    `## Metrics`,
    `- **Total Latency:** ${trace.total_latency_ms.toFixed(1)} ms (${trace.baseline_comparison.latency_saved_pct.toFixed(1)}% vs Fixed Heavy)`,
    `- **Total Cost:** $${trace.total_cost_usd.toFixed(6)} (${trace.baseline_comparison.cost_saved_pct.toFixed(1)}% saved)`,
    `- **Tokens:** ${trace.tokens_used} (${trace.prompt_tokens} prompt / ${trace.completion_tokens} completion)`,
    ``,
    `## Step-by-Step Execution Trace`,
    stepLines,
    ``,
    `## Final Answer`,
    trace.answer,
    ``,
  ].join("\n");
}

function routeBadgeClass(route: RoutePath): string {
  if (route === "fast") {
    return "border-emerald-500/35 bg-emerald-500/15 text-emerald-300";
  }
  if (route === "moderate") {
    return "border-sky-500/35 bg-sky-500/15 text-sky-300";
  }
  return "border-violet-500/35 bg-violet-500/15 text-violet-300";
}

export default function NeuroRoutePage() {
  return (
    <ViewModeProvider>
      <NeuroRouteDashboard />
    </ViewModeProvider>
  );
}

function NeuroRouteDashboard() {
  const { viewMode, setViewMode } = useViewMode();
  const isSimple = viewMode === "simple";
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [query, setQuery] = useState<string>(PRESETS[0].query);
  const [budget, setBudget] = useState<number>(0.5);
  const [maxCostUsd, setMaxCostUsd] = useState<string>("");
  const [maxLatencyMs, setMaxLatencyMs] = useState<string>("");
  const [inferLoading, setInferLoading] = useState(false);
  const [slowWait, setSlowWait] = useState(false);
  const [benchLoading, setBenchLoading] = useState(false);

  useEffect(() => {
    if (!inferLoading) {
      setSlowWait(false);
      return;
    }
    const timer = setTimeout(() => setSlowWait(true), 3000);
    return () => clearTimeout(timer);
  }, [inferLoading]);
  const [benchmarkMode, setBenchmarkMode] = useState<"modeled" | "measured">(
    "modeled"
  );
  const [resettingPolicy, setResettingPolicy] = useState(false);
  const [trainingRouter, setTrainingRouter] = useState(false);
  const [error, setError] = useState<{ message: string; raw: string } | null>(null);
  const [showErrorDetails, setShowErrorDetails] = useState<boolean>(false);
  const [benchmarkError, setBenchmarkError] = useState<{
    message: string;
    raw: string;
  } | null>(null);
  const [result, setResult] = useState<InferResponse | null>(null);
  const [streamingSteps, setStreamingSteps] = useState<StepTrace[]>([]);
  const [streamingAnswer, setStreamingAnswer] = useState<string>("");
  const [telemetry, setTelemetry] = useState<TelemetryResponse | null>(null);
  const [policyHistory, setPolicyHistory] = useState<PolicyHistoryEntry[]>([]);
  const [routerStatus, setRouterStatus] = useState<RouterStatusResponse | null>(
    null
  );
  const [benchmark, setBenchmark] = useState<BenchmarkResponse | null>(null);
  const [expandedDocs, setExpandedDocs] = useState<Record<string, boolean>>({});
  const [showWeakMatches, setShowWeakMatches] = useState<boolean>(false);
  const [verdictExpanded, setVerdictExpanded] = useState<boolean>(false);
  const [feedbackNote, setFeedbackNote] = useState<string>("");
  const [feedbackSent, setFeedbackSent] = useState<boolean | null>(null);
  const [schemaOpen, setSchemaOpen] = useState<boolean>(false);
  const [schemaText, setSchemaText] = useState<string>("");
  const [schemaError, setSchemaError] = useState<string | null>(null);
  const [lastUsedSchema, setLastUsedSchema] = useState<boolean>(false);
  const [copiedJson, setCopiedJson] = useState<boolean>(false);
  const [docs, setDocs] = useState<DocInfo[]>([]);
  const [uploadingDoc, setUploadingDoc] = useState<boolean>(false);
  const [docUploadMsg, setDocUploadMsg] = useState<string | null>(null);
  const [copiedTraceJson, setCopiedTraceJson] = useState<boolean>(false);
  const [sharedTraceUrl, setSharedTraceUrl] = useState<boolean>(false);
  const [wakingTimedOut, setWakingTimedOut] = useState<boolean>(false);
  const [retryAction, setRetryAction] = useState<(() => void) | null>(null);
  const [howItWorksOpen, setHowItWorksOpen] = useState<boolean>(false);
  const [introHidden, setIntroHidden] = useState<boolean>(false);
  const [heroForceExpanded, setHeroForceExpanded] = useState<boolean>(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [policyError, setPolicyError] = useState<string | null>(null);
  const offlineSinceRef = useRef<number | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  const showToast = useCallback((msg: string) => {
    setToastMessage(msg);
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => {
      setToastMessage(null);
      toastTimerRef.current = null;
    }, 3000);
  }, []);

  const loadInitialData = useCallback(async () => {
    try {
      const [h, t, ph, rs, dl] = await Promise.all([
        fetchHealth(),
        fetchTelemetry(),
        fetchPolicyHistory(),
        fetchRouterStatus(),
        fetchDocs(),
      ]);
      setHealth(h);
      setHealthError(null);
      setWakingTimedOut(false);
      offlineSinceRef.current = null;
      setTelemetry(t);
      setPolicyHistory(ph.history);
      setRouterStatus(rs);
      setDocs(dl.docs);
    } catch (err) {
      if (offlineSinceRef.current === null) {
        offlineSinceRef.current = Date.now();
      }
      setHealthError(
        err instanceof Error ? err.message : "Backend unreachable"
      );
    }
  }, []);

  const markOnlineAndRefresh = useCallback(async () => {
    setHealthError(null);
    setWakingTimedOut(false);
    offlineSinceRef.current = null;
    try {
      const [h, t] = await Promise.all([fetchHealth(), fetchTelemetry()]);
      setHealth(h);
      setTelemetry(t);
    } catch {
      // Ignore secondary refresh error
    }
  }, []);

  useEffect(() => {
    if (
      typeof window !== "undefined" &&
      window.localStorage.getItem("neuroroute_intro_hidden") === "1"
    ) {
      setIntroHidden(true);
    }
    offlineSinceRef.current = Date.now();
    void loadInitialData();
    const traceParam =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("trace")
        : null;
    if (traceParam) {
      void fetchTrace(traceParam)
        .then((loaded) => {
          setResult(loaded);
          setQuery(loaded.query);
          void markOnlineAndRefresh();
        })
        .catch((err) => {
          setShowErrorDetails(false);
          setError(toFriendlyError(err, "Failed to load shared trace."));
        });
    }
  }, [loadInitialData, markOnlineAndRefresh]);

  useEffect(() => {
    const isOnline = Boolean(health);
    const intervalMs = isOnline ? 30_000 : 5_000;

    const tick = () => {
      if (typeof document !== "undefined" && document.visibilityState === "hidden") {
        return;
      }
      if (!isOnline) {
        if (offlineSinceRef.current === null) {
          offlineSinceRef.current = Date.now();
        }
        if (Date.now() - offlineSinceRef.current >= 180_000) {
          setWakingTimedOut(true);
          return;
        }
        void loadInitialData();
      } else {
        void fetchHealth()
          .then((h) => {
            setHealth(h);
            setHealthError(null);
          })
          .catch(() => {
            offlineSinceRef.current = Date.now();
            setHealth(null);
          });
      }
    };

    const timer = setInterval(tick, intervalMs);
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        tick();
      }
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [health, loadInitialData]);

  const handleInfer = async (e?: React.FormEvent, overrideQuery?: string) => {
    e?.preventDefault();
    const targetQuery = (overrideQuery ?? query).trim();
    if (!targetQuery) return;
    let parsedSchema: Record<string, unknown> | undefined;
    if (schemaText.trim()) {
      try {
        const candidate = JSON.parse(schemaText);
        if (
          typeof candidate !== "object" ||
          candidate === null ||
          Array.isArray(candidate)
        ) {
          setSchemaError("JSON schema must be a JSON object.");
          return;
        }
        parsedSchema = candidate as Record<string, unknown>;
        setSchemaError(null);
      } catch {
        setSchemaError("Invalid JSON syntax in schema editor.");
        return;
      }
    } else {
      setSchemaError(null);
    }

    setInferLoading(true);
    setError(null);
    setShowErrorDetails(false);
    setExpandedDocs({});
    setShowWeakMatches(false);
    setVerdictExpanded(false);
    setResult(null);
    setStreamingSteps([]);
    setStreamingAnswer("");
    setFeedbackNote("");
    setFeedbackSent(null);
    setCopiedJson(false);
    setLastUsedSchema(Boolean(parsedSchema));
    try {
      const parsedCost = parseFloat(maxCostUsd);
      const parsedLat = parseFloat(maxLatencyMs);
      const reqPayload: InferRequest = {
        query: targetQuery,
        budget_preference: budget,
        ...(parsedSchema ? { response_schema: parsedSchema } : {}),
        ...(Number.isFinite(parsedCost) && parsedCost > 0
          ? { max_cost_usd: parsedCost }
          : {}),
        ...(Number.isFinite(parsedLat) && parsedLat > 0
          ? { max_latency_ms: parsedLat }
          : {}),
      };
      let res: InferResponse;
      try {
        res = await streamInference(reqPayload, {
          onStep: (step) => setStreamingSteps((prev) => [...prev, step]),
          onToken: (tok) => setStreamingAnswer((prev) => prev + tok),
        });
      } catch {
        res = await runInference(reqPayload);
      }
      setResult(res);
      setRetryAction(null);
      const [updatedTel, updatedHist] = await Promise.all([
        fetchTelemetry(),
        fetchPolicyHistory(),
      ]);
      setTelemetry(updatedTel);
      setPolicyHistory(updatedHist.history);
      void markOnlineAndRefresh();
    } catch (err) {
      setShowErrorDetails(false);
      setError(toFriendlyError(err, "Inference failed. Please retry."));
      setRetryAction(() => () => void handleInfer());
    } finally {
      setInferLoading(false);
    }
  };

  const handleBenchmark = async () => {
    setBenchLoading(true);
    setError(null);
    setBenchmarkError(null);
    setRetryAction(null);
    try {
      const res = await runBenchmark(benchmarkMode);
      setBenchmark(res);
      void markOnlineAndRefresh();
    } catch (err) {
      setBenchmarkError(toFriendlyError(err, "Benchmark failed. Please retry."));
    } finally {
      setBenchLoading(false);
    }
  };

  const handleResetPolicy = async () => {
    setResettingPolicy(true);
    setError(null);
    setPolicyError(null);
    try {
      await resetPolicy();
      const [updatedTel, updatedHist] = await Promise.all([
        fetchTelemetry(),
        fetchPolicyHistory(),
      ]);
      setTelemetry(updatedTel);
      setPolicyHistory(updatedHist.history);
      void markOnlineAndRefresh();
      showToast("Policies reset");
    } catch (err) {
      const msg =
        err instanceof ApiError && err.status === 401
          ? "Admin key required"
          : toFriendlyError(err, "Policy reset failed. Please retry.").message;
      const friendly = toFriendlyError(err, "Policy reset failed. Please retry.");
      setPolicyError(msg);
      setShowErrorDetails(false);
      setError({ message: msg, raw: friendly.raw });
    } finally {
      setResettingPolicy(false);
    }
  };

  const handleTrainRouter = async () => {
    setTrainingRouter(true);
    setError(null);
    try {
      const updated = await trainRouter();
      setRouterStatus(updated);
    } catch (err) {
      setShowErrorDetails(false);
      setError(toFriendlyError(err, "Router training failed. Please retry."));
    } finally {
      setTrainingRouter(false);
    }
  };

  const toggleDoc = (docId: string) => {
    setExpandedDocs((prev) => ({ ...prev, [docId]: !prev[docId] }));
  };

  const handleFeedback = async (correct: boolean) => {
    if (!result) return;
    try {
      await submitFeedback({
        trace_id: result.trace_id,
        correct,
        ...(feedbackNote.trim() ? { note: feedbackNote.trim() } : {}),
      });
      setFeedbackSent(correct);
      const [updatedTel, updatedHist] = await Promise.all([
        fetchTelemetry(),
        fetchPolicyHistory(),
      ]);
      setTelemetry(updatedTel);
      setPolicyHistory(updatedHist.history);
    } catch (err) {
      setShowErrorDetails(false);
      setError(toFriendlyError(err, "Feedback submission failed. Please retry."));
    }
  };

  const handleDocUpload = async (file: File | undefined) => {
    if (!file) return;
    setUploadingDoc(true);
    setDocUploadMsg(null);
    try {
      const res = await uploadDoc(file);
      const updated = await fetchDocs();
      setDocs(updated.docs);
      setDocUploadMsg(
        `Indexed ${res.doc.filename} (${res.doc.chunk_count} chunks, ${res.total_docs} docs total).`
      );
    } catch (err) {
      setDocUploadMsg(toFriendlyError(err, "Document upload failed.").message);
    } finally {
      setUploadingDoc(false);
    }
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#09090B]">
      {/* Compact Top Telemetry Header Bar */}
      <header className="sticky top-0 z-20 border-b border-zinc-800/90 bg-[#09090B]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-7 w-7 items-center justify-center rounded-md border border-zinc-700/80 bg-[#111113] font-mono text-xs font-bold text-emerald-400">
              NR
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-tight text-zinc-100">
                NeuroRoute
              </h1>
              <p className="text-xs text-zinc-300">
                {HERO.tagline}
              </p>
              {!isSimple && (
                <p className="text-[11px] text-zinc-400">
                  SNH-AI-02 Observability Console · Default gate 0.75 · adaptive per category
                </p>
              )}
              {!isSimple && health?.tiers_identical && (
                <p className="text-[11px] text-amber-300/90">
                  All tiers use the same model; cost savings come only from skipping extra steps.
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] tabular-nums">
            <div
              role="group"
              aria-label="View mode"
              className="inline-flex rounded-lg border border-zinc-800 bg-[#111113] p-0.5 font-sans text-xs"
            >
              <button
                type="button"
                onClick={() => {
                  setViewMode("simple");
                  setHeroForceExpanded(false);
                }}
                aria-pressed={isSimple}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  isSimple
                    ? "bg-zinc-200 text-zinc-950"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Simple
              </button>
              <button
                type="button"
                onClick={() => setViewMode("engineer")}
                aria-pressed={!isSimple}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  !isSimple
                    ? "bg-zinc-200 text-zinc-950"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Engineer
              </button>
            </div>
            <button
              type="button"
              onClick={() => {
                setIntroHidden(false);
                setHeroForceExpanded(true);
                if (typeof window !== "undefined") {
                  window.localStorage.removeItem("neuroroute_intro_hidden");
                }
              }}
              className="rounded-md border border-zinc-800 bg-[#111113] px-2.5 py-1 font-sans text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-zinc-100"
            >
              What is this?
            </button>
            <button
              type="button"
              onClick={() => setHowItWorksOpen(true)}
              className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-[#111113] px-2.5 py-1 font-sans text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-zinc-100"
            >
              <Info className="h-3.5 w-3.5 text-sky-400" />
              How it works
            </button>
            {health ? (
              <span
                title={
                  health.mode === "degraded"
                    ? health.last_live_error ||
                      "Live Gemini call failed; falling back to simulation"
                    : undefined
                }
                className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 ${
                  health.mode === "degraded"
                    ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
                    : health.mode === "live"
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : "border-zinc-700 bg-[#111113] text-zinc-300"
                }`}
              >
                <Activity className="h-3 w-3" />
                {health.mode === "degraded"
                  ? "AI busy: using built-in engine"
                  : health.mode === "live"
                    ? "Live AI"
                    : "Built-in answer engine"}
              </span>
            ) : wakingTimedOut ? (
              <div className="inline-flex items-center gap-2">
                <span
                  title={healthError || "Backend unreachable"}
                  className="inline-flex items-center gap-1.5 rounded-md border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-rose-300"
                >
                  <ShieldAlert className="h-3 w-3" />
                  Backend Offline
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setWakingTimedOut(false);
                    offlineSinceRef.current = Date.now();
                    void loadInitialData();
                  }}
                  className="inline-flex items-center gap-1 rounded-md border border-zinc-700 bg-zinc-900 px-2 py-1 text-zinc-200 transition hover:border-zinc-500"
                >
                  <RotateCw className="h-3 w-3" />
                  Retry
                </button>
              </div>
            ) : (
              <span
                title={healthError || "Waking up server… (free tier, ~30–60 s)"}
                className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/35 bg-amber-500/10 px-2.5 py-1 text-amber-300"
              >
                <Loader2 className="h-3 w-3 animate-spin" />
                Waking up server… (free tier, ~30–60 s)
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-4 px-4 py-5">
        <HeroSection
          collapsed={isSimple ? introHidden : !heroForceExpanded}
          onDismiss={() => {
            setIntroHidden(true);
            setHeroForceExpanded(false);
            if (typeof window !== "undefined") {
              window.localStorage.setItem("neuroroute_intro_hidden", "1");
            }
          }}
        />

        {/* Query Composer & Controls */}
        <section className="space-y-3.5 rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
          <div className="flex items-center gap-1.5 overflow-x-auto whitespace-nowrap pb-1 sm:flex-wrap sm:overflow-visible sm:pb-0">
            <span className="mr-1 shrink-0 text-[11px] font-medium uppercase tracking-wider text-zinc-400">
              {L("presetsHeading", viewMode)}
            </span>
            {PRESETS.filter((p) => !p.liveOnly || health?.mode === "live").map((p) => (
              <button
                key={p.labelKey}
                type="button"
                onClick={() => {
                  setQuery(p.query);
                  setBudget(p.budget);
                }}
                className="shrink-0 rounded-md border border-zinc-800 bg-[#09090B] px-2.5 py-1 text-xs font-medium text-zinc-300 transition hover:border-zinc-600 hover:text-zinc-100"
              >
                {L(p.labelKey, viewMode)}
              </button>
            ))}
            {!isSimple && (
              <button
                type="button"
                onClick={() => setSchemaOpen((prev) => !prev)}
                className={`ml-auto inline-flex shrink-0 items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                  schemaOpen || schemaText.trim()
                    ? "border-sky-500/40 bg-sky-500/10 text-sky-300"
                    : "border-zinc-700 bg-zinc-900 text-zinc-300 hover:border-zinc-500 hover:text-zinc-100"
                }`}
              >
                <Braces className="h-3.5 w-3.5" />
                JSON schema
              </button>
            )}
          </div>

          {!isSimple && schemaOpen && (
            <div className="space-y-2 rounded-lg border border-zinc-800 bg-[#09090B] p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-400">
                  Structured Output JSON Schema
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setSchemaText(SAMPLE_JSON_SCHEMA);
                      setSchemaError(null);
                    }}
                    className="rounded border border-zinc-800 bg-[#111113] px-2 py-0.5 text-[11px] text-zinc-300 hover:border-zinc-600"
                  >
                    Load sample schema
                  </button>
                  {schemaText && (
                    <button
                      type="button"
                      onClick={() => {
                        setSchemaText("");
                        setSchemaError(null);
                      }}
                      className="rounded border border-zinc-800 bg-[#111113] px-2 py-0.5 text-[11px] text-zinc-400 hover:border-zinc-600"
                    >
                      Clear
                    </button>
                  )}
                </div>
              </div>
              <textarea
                value={schemaText}
                onChange={(e) => {
                  setSchemaText(e.target.value);
                  if (schemaError) setSchemaError(null);
                }}
                rows={5}
                placeholder='{"type": "object", "required": ["answer"], "properties": {"answer": {"type": "string"}}}'
                className="w-full rounded-md border border-zinc-800 bg-[#111113] p-2.5 font-mono text-xs text-zinc-200 placeholder-zinc-600 focus:border-zinc-500 focus:outline-none"
              />
              {schemaError && (
                <div className="text-xs text-rose-400">{schemaError}</div>
              )}
            </div>
          )}

          <form onSubmit={handleInfer} className="space-y-3">
            <div>
              <label
                htmlFor="inference-query"
                className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-zinc-400"
              >
                Query
              </label>
              <textarea
                id="inference-query"
                aria-label="Inference query"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                    e.preventDefault();
                    if (!inferLoading && query.trim() && health) {
                      void handleInfer();
                    }
                  }
                }}
                rows={2}
                placeholder="Enter an inference query…"
                className="w-full rounded-lg border border-zinc-800 bg-[#09090B] px-3.5 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 focus:border-zinc-500 focus:outline-none"
              />
              <p className="mt-1 text-[11px] text-zinc-400">
                Ctrl/⌘ + Enter to run
              </p>
            </div>

            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex-1 space-y-1">
                <div className="flex justify-between text-xs text-zinc-400">
                  <span>{L("sliderTitle", viewMode)}</span>
                  {!isSimple && (
                    <span className="font-mono tabular-nums text-zinc-200">
                      {budget.toFixed(2)}{" "}
                      <span className="text-zinc-400">
                        {budget <= 0.25
                          ? "(Cost-Saver)"
                          : budget >= 0.75
                            ? "(Max-Accuracy)"
                            : "(Balanced)"}
                      </span>
                    </span>
                  )}
                </div>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={budget}
                  aria-label="Budget versus accuracy preference"
                  aria-valuetext={`${budget.toFixed(2)}, ${
                    budget <= 0.25
                      ? "cost-saver"
                      : budget >= 0.75
                        ? "max-accuracy"
                        : "balanced"
                  }`}
                  onChange={(e) => setBudget(parseFloat(e.target.value))}
                  className="w-full accent-emerald-400"
                />
                <div className="flex justify-between text-[11px] text-zinc-500">
                  <span>{L("sliderLeft", viewMode)}</span>
                  <span>{L("sliderMid", viewMode)}</span>
                  <span>{L("sliderRight", viewMode)}</span>
                </div>
                {isSimple && (
                  <p className="text-[11px] text-zinc-400">
                    {budget <= 0.25
                      ? "Prefers the cheapest route; may skip extra checks on borderline questions."
                      : budget >= 0.75
                        ? "Prefers careful analysis; costs more but checks more."
                        : "Balances cost and care."}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
                {!isSimple && (
                <div className="flex items-center gap-2">
                  <input
                    type="number"
                    min="0.000001"
                    step="0.0001"
                    value={maxCostUsd}
                    onChange={(e) => setMaxCostUsd(e.target.value)}
                    placeholder="Max $ (opt)"
                    aria-label="Max cost USD"
                    className="w-28 rounded-lg border border-zinc-800 bg-[#09090B] px-2.5 py-2 font-mono text-xs text-zinc-200 placeholder-zinc-600 focus:border-zinc-500 focus:outline-none"
                  />
                  <input
                    type="number"
                    min="1"
                    step="50"
                    value={maxLatencyMs}
                    onChange={(e) => setMaxLatencyMs(e.target.value)}
                    placeholder="Max ms (opt)"
                    aria-label="Max latency ms"
                    className="w-28 rounded-lg border border-zinc-800 bg-[#09090B] px-2.5 py-2 font-mono text-xs text-zinc-200 placeholder-zinc-600 focus:border-zinc-500 focus:outline-none"
                  />
                  <div className="inline-flex rounded-lg border border-zinc-800 bg-[#09090B] p-0.5 text-[11px]">
                    {(["modeled", "measured"] as const).map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setBenchmarkMode(m)}
                        className={`rounded-md px-2 py-1 font-medium capitalize transition ${
                          benchmarkMode === m
                            ? "bg-zinc-200 text-zinc-950"
                            : "text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                </div>
                )}
                <div className="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:items-center">
                  <button
                    type="submit"
                    disabled={inferLoading || !query.trim() || !health}
                    title={!health ? "Waking up server… (free tier, ~30–60 s)" : undefined}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-zinc-100 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-white disabled:opacity-50 sm:w-auto"
                  >
                    <Play className="h-3.5 w-3.5" />
                    {inferLoading ? (isSimple ? "Asking..." : "Running…") : L("runButton", viewMode)}
                  </button>
                  <button
                    type="button"
                    onClick={handleBenchmark}
                    disabled={benchLoading || !health}
                    title={!health ? "Waking up server… (free tier, ~30–60 s)" : undefined}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-4 py-2 text-xs font-semibold text-zinc-200 transition hover:border-zinc-500 hover:bg-zinc-800 disabled:opacity-50 sm:w-auto"
                  >
                    <BarChart3 className="h-3.5 w-3.5" />
                    {benchLoading
                      ? isSimple
                        ? "Running test..."
                        : "Benchmarking…"
                      : isSimple
                        ? telemetry?.benchmark_size
                          ? L("benchmarkButton", viewMode).replace("{N}", String(telemetry.benchmark_size))
                          : "Run the benchmark test"
                        : L("benchmarkButton", viewMode)}
                  </button>
                </div>
              </div>
            </div>
            {inferLoading && slowWait && (
              <p className="text-right text-[11px] text-zinc-400">
                {isSimple
                  ? "Taking the careful route: a stronger model and a second check can take 10-20 seconds."
                  : "high_risk path in progress"}
              </p>
            )}
          </form>

          {error && (
            <div
              role="alert"
              aria-live="polite"
              className="space-y-2 rounded-lg border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-300"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>{error.message}</span>
                <div className="flex items-center gap-2">
                  {error.raw && error.raw !== error.message && (
                    <button
                      type="button"
                      onClick={() => setShowErrorDetails((prev) => !prev)}
                      className="text-[11px] underline decoration-rose-400/60 underline-offset-2 hover:text-rose-200"
                    >
                      {showErrorDetails ? "Hide details" : "Details"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setError(null);
                      setShowErrorDetails(false);
                      if (retryAction) {
                        retryAction();
                      } else {
                        void loadInitialData();
                      }
                    }}
                    className="inline-flex items-center gap-1 rounded border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 text-[11px] font-medium text-rose-200 transition hover:bg-rose-500/25"
                  >
                    <RotateCw className="h-3 w-3" />
                    Retry
                  </button>
                </div>
              </div>
              {showErrorDetails && (
                <pre className="overflow-x-auto rounded border border-rose-500/25 bg-[#09090B] p-2 font-mono text-[11px] text-rose-200/90">
                  {error.raw}
                </pre>
              )}
            </div>
          )}
        </section>

        {/* Interactive SVG + Animated Execution Pipeline */}
        <PathwayGraph
          result={result}
          streamingSteps={streamingSteps}
          loading={inferLoading}
        />

        {/* Streaming Preview while awaiting final result */}
        {!result && inferLoading && streamingAnswer && (
          <section className="rounded-xl border border-zinc-800/90 bg-[#111113] p-4">
            <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-sky-400">
              Streaming Answer…
            </div>
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-zinc-100">
              {streamingAnswer}
            </p>
          </section>
        )}

        {/* Answer & Evidence Output Panel */}
        {result && (
          <section className="rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              {isSimple ? (
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 font-medium ${routeBadgeClass(
                      result.route
                    )}`}
                  >
                    {fmtRoute(result.route, "simple")}
                  </span>
                  {result.cache_hit && (
                    <span className="rounded-md border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 font-medium text-emerald-300">
                      From memory
                    </span>
                  )}
                  {result.escalated && (
                    <span className="rounded-md border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 font-medium text-amber-300">
                      Second opinion requested
                    </span>
                  )}
                </div>
              ) : (
              <div className="flex flex-wrap items-center gap-1.5 font-mono text-xs tabular-nums">
                <span
                  className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-0.5 font-semibold ${routeBadgeClass(
                    result.route
                  )}`}
                >
                  <Zap className="h-3 w-3" />
                  {result.route}
                </span>
                {result.policy_category && (
                  <span
                    title="Category used for policy learning; the route may differ."
                    className="rounded-md border border-zinc-800 bg-[#09090B] px-2.5 py-0.5 text-zinc-300"
                  >
                    · {result.policy_category}
                  </span>
                )}
                <span className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-[#09090B] px-2.5 py-0.5 text-zinc-200">
                  <Sparkles className="h-3 w-3 text-zinc-400" />
                  {fmtConfidence(result.confidence, "engineer")}
                </span>
                <span className="rounded-md border border-zinc-800 bg-[#09090B] px-2.5 py-0.5 text-zinc-400">
                  {result.execution_mode}
                </span>
                {result.cache_hit && (
                  <span
                    title={
                      result.cache_type === "semantic" && result.cached_query
                        ? `Matched cached query: "${result.cached_query}"`
                        : undefined
                    }
                    className="rounded-md border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-300"
                  >
                    {result.cache_type === "semantic"
                      ? `SEMANTIC HIT ${(result.cache_similarity ?? 0).toFixed(2)}`
                      : "CACHE HIT"}
                  </span>
                )}
                {result.promoted_by_policy && (
                  <span className="rounded-md border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 font-semibold text-amber-300">
                    POLICY PROMOTED
                  </span>
                )}
                {(() => {
                  const verifierMode =
                    result.verifier_mode ??
                    (result.steps.some((s) => s.node_type === "verifier")
                      ? result.execution_mode === "simulated"
                        ? "skipped_offline"
                        : "live"
                      : "not_run");
                  if (verifierMode === "not_run") return null;
                  if (verifierMode === "live" && result.verified === true) {
                    return (
                      <span className="rounded-md border border-emerald-500/35 bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-300">
                        Verified
                      </span>
                    );
                  }
                  if (verifierMode === "failed") {
                    return (
                      <span className="rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-0.5 font-medium text-zinc-300">
                        Not checked (AI busy)
                      </span>
                    );
                  }
                  if (verifierMode === "skipped_offline") {
                    return (
                      <span className="rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-0.5 font-medium text-zinc-300">
                        Not checked (built-in engine)
                      </span>
                    );
                  }
                  return (
                    <span className="rounded-md border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 font-semibold text-amber-300">
                      Checker found issues
                    </span>
                  );
                })()}
                {result.budget_capped && (
                  <span className="rounded-md border border-amber-500/45 bg-amber-500/15 px-2.5 py-0.5 font-semibold text-amber-300">
                    BUDGET CAPPED
                  </span>
                )}
              </div>
              )}

              {!isSimple && (() => {
                const complexDisplay =
                  health?.model_display_names?.complex || "Gemini 3.5 Flash";
                const basis = result.baseline_comparison.basis ?? "estimated";
                const sampleCount = result.baseline_comparison.baseline_sample_count ?? 0;
                const basisTitle =
                  basis === "estimated"
                    ? sampleCount >= 3
                      ? `Estimated from ${sampleCount} recent careful-analysis runs (${complexDisplay} + second check).`
                      : `Estimated from default values (${complexDisplay} + second check).`
                    : `Compared with sending this question straight to ${complexDisplay} plus a second check.`;
                const costPct = result.baseline_comparison.cost_saved_pct;
                const latPct = result.baseline_comparison.latency_saved_pct;
                const costBadgeCls =
                  costPct > 0.5
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : costPct < -0.5
                      ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                      : "border-zinc-700 bg-zinc-900 text-zinc-300";
                const latBadgeCls =
                  latPct > 0.5
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : latPct < -0.5
                      ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                      : "border-zinc-700 bg-zinc-900 text-zinc-300";
                return (
              <div className="flex flex-wrap gap-1.5 font-mono text-[11px] tabular-nums">
                <span
                  title={basisTitle}
                  className={`rounded-md border px-2.5 py-0.5 ${costBadgeCls}`}
                >
                  {costPct > 0.5
                    ? `${fmtSavingsPct(costPct)} cheaper than always using the stronger model`
                    : costPct < -0.5
                      ? `${Math.round(Math.abs(costPct))}% more than the stronger model (extra checks)`
                      : "Same cost as the stronger model (this question needed it)"}{" "}
                  (${result.total_cost_usd.toFixed(6)})
                  {basis === "estimated" && (
                    <span className="ml-1 text-zinc-400">est.</span>
                  )}
                </span>
                <span
                  title={basisTitle}
                  className={`rounded-md border px-2.5 py-0.5 ${latBadgeCls}`}
                >
                  {latPct > 0.5
                    ? `${fmtSavingsPct(latPct)} faster`
                    : latPct < -0.5
                      ? `${Math.round(Math.abs(latPct))}% slower (extra care)`
                      : "Same speed as the stronger model"}{" "}
                  ({result.cache_hit ? "cache hit, 0 tokens" : `${result.total_latency_ms.toFixed(1)} ms`})
                  {basis === "estimated" && (
                    <span className="ml-1 text-zinc-400">est.</span>
                  )}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    void navigator.clipboard?.writeText(
                      JSON.stringify(result, null, 2)
                    );
                    setCopiedTraceJson(true);
                    setTimeout(() => setCopiedTraceJson(false), 1800);
                  }}
                  className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-[#09090B] px-2.5 py-0.5 text-zinc-300 transition hover:border-zinc-600 hover:text-zinc-100"
                >
                  {copiedTraceJson ? (
                    <>
                      <Check className="h-3 w-3 text-emerald-400" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3 w-3" />
                      Copy JSON
                    </>
                  )}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const md = buildTraceMarkdown(result);
                    const blob = new Blob([md], {
                      type: "text/markdown;charset=utf-8",
                    });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement("a");
                    a.href = url;
                    a.download = `neuroroute-trace-${result.trace_id.slice(0, 8)}.md`;
                    a.click();
                    URL.revokeObjectURL(url);
                  }}
                  className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-[#09090B] px-2.5 py-0.5 text-zinc-300 transition hover:border-zinc-600 hover:text-zinc-100"
                >
                  <Download className="h-3 w-3" />
                  Download Markdown
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const shareUrl = `${window.location.origin}${window.location.pathname}?trace=${encodeURIComponent(result.trace_id)}`;
                    void navigator.clipboard?.writeText(shareUrl);
                    setSharedTraceUrl(true);
                    setTimeout(() => setSharedTraceUrl(false), 1800);
                  }}
                  className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-[#09090B] px-2.5 py-0.5 text-zinc-300 transition hover:border-zinc-600 hover:text-zinc-100"
                >
                  {sharedTraceUrl ? (
                    <>
                      <Check className="h-3 w-3 text-emerald-400" />
                      Link copied
                    </>
                  ) : (
                    <>
                      <Share2 className="h-3 w-3" />
                      Share
                    </>
                  )}
                </button>
              </div>
                );
              })()}
            </div>

            {result.execution_mode === "simulated" && health?.mode !== "live" && (
              <div
                title={result.fallback_reason || undefined}
                className="mb-3 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200"
              >
                <div className="font-medium text-amber-300">
                  Offline mode: no external AI is being called.
                </div>
                <div className="mt-0.5 text-[11px] text-amber-200/85">
                  Answers come from built-in facts, your company documents and an exact calculator. Routing, escalation and cost decisions are real.
                </div>
                {!isSimple && result.fallback_reason && (
                  <div className="mt-0.5 font-mono text-[11px] text-amber-300/75">
                    {result.fallback_reason}
                  </div>
                )}
              </div>
            )}

            {result.execution_mode === "mixed" &&
              result.answer_source === "built_in_engine" && (
                <div
                  title={result.fallback_reason || undefined}
                  className="mb-3 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200"
                >
                  {isSimple ? (
                    <div>
                      The AI was busy for one step, so the built-in engine wrote this answer.
                      {result.verifier_mode === "live"
                        ? " It was still checked by a second AI."
                        : ""}
                    </div>
                  ) : (
                    <div className="font-mono text-[11px] text-amber-300">
                      mixed: fallback on{" "}
                      {(result.fallback_steps && result.fallback_steps.length > 0
                        ? result.fallback_steps
                        : ["unknown step"]
                      ).join(", ")}
                    </div>
                  )}
                </div>
              )}

            {(() => {
              const hasStrongDocs = result.rag_sources.some((s) => s.score >= 0.25);
              const hasSuccessTool = result.tool_outputs.some((t) => t.success);
              const hasVerifierEvidence =
                Boolean(result.verifier_verdict) ||
                result.steps.some((s) => s.node_type === "verifier");
              const showEvidencePanel =
                hasStrongDocs || hasSuccessTool || hasVerifierEvidence;
              return (
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
              {/* Model Final Answer */}
              <div
                aria-live="polite"
                className={`rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3.5 ${
                  showEvidencePanel ? "lg:col-span-2" : "lg:col-span-3"
                }`}
              >
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                    {lastUsedSchema ? "Structured JSON Output" : "Final Answer"}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={inferLoading || !health}
                      onClick={() => {
                        setQuery(result.query);
                        void handleInfer(undefined, result.query);
                      }}
                      className="inline-flex items-center gap-1 rounded border border-zinc-800 bg-[#111113] px-2 py-0.5 text-[11px] text-zinc-300 transition hover:border-zinc-600 hover:text-zinc-100 disabled:opacity-50"
                    >
                      <RotateCw className="h-3 w-3" />
                      Run again
                    </button>
                    {lastUsedSchema && (
                      <button
                        type="button"
                        onClick={() => {
                          void navigator.clipboard?.writeText(result.answer);
                          setCopiedJson(true);
                          setTimeout(() => setCopiedJson(false), 1800);
                        }}
                        className="inline-flex items-center gap-1 rounded border border-zinc-800 bg-[#111113] px-2 py-0.5 text-[11px] text-zinc-300 transition hover:border-zinc-600"
                      >
                        {copiedJson ? (
                          <>
                            <Check className="h-3 w-3 text-emerald-400" />
                            Copied
                          </>
                        ) : (
                          <>
                            <Copy className="h-3 w-3" />
                            Copy JSON
                          </>
                        )}
                      </button>
                    )}
                  </div>
                </div>
                {result.story && result.story.length > 0 && (
                  <ul className="mb-3 space-y-1 rounded-lg border border-zinc-800 bg-[#111113] px-3 py-2 text-xs leading-relaxed text-zinc-200">
                    {result.story.map((line, idx) => (
                      <li key={idx} className="flex items-start gap-2">
                        <span aria-hidden="true" className="text-zinc-400">
                          •
                        </span>
                        <span>{line}</span>
                      </li>
                    ))}
                  </ul>
                )}

                {isSimple && (() => {
                  const complexDisplay =
                    health?.model_display_names?.complex || "Gemini 3.5 Flash";
                  const costPct = result.baseline_comparison.cost_saved_pct;
                  const latPct = result.baseline_comparison.latency_saved_pct;
                  const basis = result.baseline_comparison.basis ?? "estimated";
                  const sampleCount = result.baseline_comparison.baseline_sample_count ?? 0;
                  const basisTitle =
                    basis === "estimated"
                      ? sampleCount >= 3
                        ? `Estimated from ${sampleCount} recent careful-analysis runs (${complexDisplay} + second check).`
                        : `Estimated from default values (${complexDisplay} + second check).`
                      : `Compared with sending this question straight to ${complexDisplay} plus a second check.`;
                  const costCls =
                    costPct > 0.5
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : costPct < -0.5
                        ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                        : "border-zinc-700 bg-zinc-900 text-zinc-300";
                  const costLabel =
                    costPct > 0.5
                      ? `${fmtSavingsPct(costPct)} cheaper than always using the stronger model`
                      : costPct < -0.5
                        ? `${Math.round(Math.abs(costPct))}% more than the stronger model (extra checks)`
                        : "Same cost as the stronger model (this question needed it)";
                  const latCls =
                    latPct > 0.5
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : latPct < -0.5
                        ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                        : "border-zinc-700 bg-zinc-900 text-zinc-300";
                  const latLabel =
                    latPct > 0.5
                      ? `${fmtSavingsPct(latPct)} faster`
                      : latPct < -0.5
                        ? `${Math.round(Math.abs(latPct))}% slower (extra care)`
                        : "Same speed as the stronger model";
                  const verifierMode =
                    result.verifier_mode ??
                    (result.steps.some((s) => s.node_type === "verifier")
                      ? result.execution_mode === "simulated"
                        ? "skipped_offline"
                        : "live"
                      : "not_run");
                  const verificationChip =
                    verifierMode === "not_run"
                      ? null
                      : verifierMode === "live" && result.verified === true
                        ? {
                            label: "Verified",
                            cls: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
                          }
                        : verifierMode === "failed"
                          ? {
                              label: "Not checked (AI busy)",
                              cls: "border-zinc-700 bg-zinc-900 text-zinc-300",
                            }
                          : verifierMode === "skipped_offline"
                            ? {
                                label: "Not checked (built-in engine)",
                                cls: "border-zinc-700 bg-zinc-900 text-zinc-300",
                              }
                            : {
                                label: "Checker found issues",
                                cls: "border-amber-500/40 bg-amber-500/10 text-amber-300",
                              };

                  return (
                    <div className="mb-3 flex flex-wrap gap-1.5 text-[11px]">
                      <span
                        className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-medium ${routeBadgeClass(
                          result.route
                        )}`}
                      >
                        {fmtRoute(result.route, "simple")}
                      </span>
                      <span
                        title={`$${result.total_cost_usd.toFixed(6)} USD`}
                        className="rounded-md border border-zinc-800 bg-[#111113] px-2 py-0.5 font-mono tabular-nums text-zinc-300"
                      >
                        {fmtMoney(result.total_cost_usd, "simple")}
                      </span>
                      <span className="rounded-md border border-zinc-800 bg-[#111113] px-2 py-0.5 font-mono tabular-nums text-zinc-300">
                        {result.cache_hit
                          ? "Reused a saved answer instantly"
                          : fmtTime(result.total_latency_ms, "simple")}
                      </span>
                      <span className="rounded-md border border-zinc-800 bg-[#111113] px-2 py-0.5 text-zinc-300">
                        {fmtConfidence(result.confidence, "simple", result.answer_completeness)}
                      </span>
                      <span
                        title={basisTitle}
                        className={`rounded-md border px-2 py-0.5 font-medium ${costCls}`}
                      >
                        {costLabel}
                        {basis === "estimated" && (
                          <span className="ml-1 text-zinc-400">est.</span>
                        )}
                      </span>
                      <span
                        title={basisTitle}
                        className={`rounded-md border px-2 py-0.5 font-medium ${latCls}`}
                      >
                        {latLabel}
                        {basis === "estimated" && (
                          <span className="ml-1 text-zinc-400">est.</span>
                        )}
                      </span>
                      {verificationChip && (
                        <span className={`rounded-md border px-2 py-0.5 font-medium ${verificationChip.cls}`}>
                          {verificationChip.label}
                        </span>
                      )}
                    </div>
                  );
                })()}

                {lastUsedSchema ? (
                  <pre className="overflow-x-auto rounded-md border border-zinc-800 bg-[#111113] p-3 font-mono text-xs leading-relaxed text-zinc-200">
                    <code>{renderHighlightedJson(result.answer)}</code>
                  </pre>
                ) : (
                  <div className="space-y-2 text-sm leading-relaxed text-zinc-100">
                    <ReactMarkdown
                      components={{
                        p: ({ children }) => <p className="leading-relaxed">{children}</p>,
                        strong: ({ children }) => (
                          <strong className="font-semibold text-white">{children}</strong>
                        ),
                        em: ({ children }) => <em className="italic text-zinc-200">{children}</em>,
                        h1: ({ children }) => (
                          <p className="font-semibold text-white">{children}</p>
                        ),
                        h2: ({ children }) => (
                          <p className="font-semibold text-white">{children}</p>
                        ),
                        h3: ({ children }) => (
                          <p className="font-semibold text-white">{children}</p>
                        ),
                        ul: ({ children }) => (
                          <ul className="list-disc space-y-1 pl-5">{children}</ul>
                        ),
                        ol: ({ children }) => (
                          <ol className="list-decimal space-y-1 pl-5">{children}</ol>
                        ),
                        li: ({ children }) => <li className="leading-relaxed">{children}</li>,
                        code: ({ children }) => (
                          <code className="rounded bg-zinc-800 px-1 py-0.5 font-mono text-xs text-zinc-200">
                            {children}
                          </code>
                        ),
                        a: ({ href, children }) => (
                          <a
                            href={href}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-sky-400 underline decoration-sky-500/50 underline-offset-2 hover:text-sky-300"
                          >
                            {children}
                          </a>
                        ),
                      }}
                    >
                      {result.answer}
                    </ReactMarkdown>
                  </div>
                )}
                {result.offline_source && (
                  <div className="mt-2 text-[11px] text-zinc-400">
                    {result.offline_source === "built_in_facts"
                      ? "Source: built-in facts"
                      : result.offline_source === "conversion"
                        ? "Source: unit conversion (exact formula)"
                        : result.offline_source === "calculator"
                          ? "Source: calculator (exact)"
                          : result.offline_source === "documents"
                            ? "Source: company documents"
                            : "Source: none (needs live AI)"}
                  </div>
                )}
                {!showEvidencePanel && (
                  <p className="mt-2 text-[11px] text-zinc-400">
                    {isSimple
                      ? "No documents or calculations were needed for this question."
                      : "No RAG sources, tool outputs or verifier for this request."}
                  </p>
                )}
                <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-zinc-800/80 pt-2.5">
                  <span className="text-[11px] text-zinc-400">Rate answer:</span>
                  <button
                    type="button"
                    onClick={() => void handleFeedback(true)}
                    disabled={feedbackSent !== null}
                    className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] transition ${
                      feedbackSent === true
                        ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                        : "border-zinc-800 bg-[#111113] text-zinc-300 hover:border-zinc-600"
                    }`}
                  >
                    <ThumbsUp className="h-3 w-3" />
                    Correct
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleFeedback(false)}
                    disabled={feedbackSent !== null}
                    className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] transition ${
                      feedbackSent === false
                        ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
                        : "border-zinc-800 bg-[#111113] text-zinc-300 hover:border-zinc-600"
                    }`}
                  >
                    <ThumbsDown className="h-3 w-3" />
                    Incorrect
                  </button>
                  <input
                    type="text"
                    value={feedbackNote}
                    onChange={(e) => setFeedbackNote(e.target.value)}
                    disabled={feedbackSent !== null}
                    placeholder="Optional feedback note…"
                    className="min-w-[160px] flex-1 rounded border border-zinc-800 bg-[#111113] px-2 py-1 text-[11px] text-zinc-200 placeholder-zinc-600 focus:border-zinc-600 focus:outline-none"
                  />
                </div>
              </div>

              {/* Evidence Output (RAG Citations + AST Sandbox + Verifier) */}
              {showEvidencePanel && (
              <div className="self-start space-y-2.5 rounded-lg border border-zinc-800/80 bg-[#09090B]/90 p-3.5 text-xs">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                  {L("evidenceTitle", viewMode)}
                </div>

                {result.rag_sources.length > 0 && (() => {
                  const strongSources = result.rag_sources.filter(
                    (s) => s.score >= 0.25
                  );
                  const weakSources = result.rag_sources.filter(
                    (s) => s.score < 0.25
                  );
                  const renderSourceCard = (
                    src: (typeof result.rag_sources)[number],
                    idx: number,
                    weak: boolean
                  ) => {
                    const docKey = `${weak ? "weak-" : ""}${src.doc_id}-${idx}`;
                    const open = !!expandedDocs[docKey];
                    const barPct = Math.min(100, Math.max(4, Math.round(src.score * 100)));
                    return (
                      <div
                        key={docKey}
                        className="rounded border border-zinc-800 bg-[#111113]"
                      >
                        <button
                          type="button"
                          onClick={() => toggleDoc(docKey)}
                          className={`flex w-full items-center justify-between gap-2 px-2.5 py-1.5 text-left font-mono text-[11px] hover:bg-zinc-900 ${
                            weak ? "text-zinc-400" : "text-zinc-200"
                          }`}
                        >
                          <span className="flex min-w-0 items-center gap-1.5">
                            {open ? (
                              <ChevronDown className="h-3 w-3 shrink-0 text-zinc-400" />
                            ) : (
                              <ChevronRight className="h-3 w-3 shrink-0 text-zinc-400" />
                            )}
                            <span className="truncate">{src.doc_id}</span>
                          </span>
                          <span className="flex shrink-0 items-center gap-1.5">
                            <span className="h-1.5 w-12 overflow-hidden rounded-full bg-zinc-800">
                              <span
                                className={`block h-full rounded-full ${
                                  weak ? "bg-zinc-500" : "bg-sky-400"
                                }`}
                                style={{ width: `${barPct}%` }}
                              />
                            </span>
                            <span
                              className={`tabular-nums ${
                                weak ? "text-zinc-400" : "text-sky-300"
                              }`}
                            >
                              {src.score.toFixed(2)}
                            </span>
                          </span>
                        </button>
                        {open && (
                          <p className="border-t border-zinc-800 px-2.5 py-2 text-[11px] leading-relaxed text-zinc-400">
                            {src.snippet}
                          </p>
                        )}
                      </div>
                    );
                  };

                  return (
                    <div className="space-y-1.5">
                      <div className="flex items-center gap-1.5 text-[11px] font-medium text-sky-300">
                        <BookOpen className="h-3.5 w-3.5" />
                        {isSimple
                          ? `${plural(strongSources.length, "Company document", "Company documents")} (${strongSources.length})`
                          : `${plural(strongSources.length, "RAG Source", "RAG Sources")} (${strongSources.length})`}
                      </div>
                      {strongSources.length === 0 && (
                        <p className="text-[11px] text-zinc-400">
                          No strong citations (≥ 0.25).
                        </p>
                      )}
                      {strongSources.map((src, idx) =>
                        renderSourceCard(src, idx, false)
                      )}
                      {weakSources.length > 0 && (
                        <div className="pt-1">
                          <button
                            type="button"
                            onClick={() => setShowWeakMatches((prev) => !prev)}
                            className="inline-flex items-center gap-1 text-[11px] text-zinc-400 hover:text-zinc-300"
                          >
                            {showWeakMatches ? (
                              <ChevronDown className="h-3 w-3" />
                            ) : (
                              <ChevronRight className="h-3 w-3" />
                            )}
                            {plural(weakSources.length, "Weak match", "Weak matches")} ({weakSources.length})
                          </button>
                          {showWeakMatches && (
                            <div className="mt-1.5 space-y-1.5">
                              {weakSources.map((src, idx) =>
                                renderSourceCard(src, idx, true)
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })()}

                {result.tool_outputs.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-violet-300">
                      <Terminal className="h-3.5 w-3.5" />
                      {isSimple ? "Exact calculator" : "Python AST Sandbox"}
                    </div>
                    {result.tool_outputs.map((tool, idx) => (
                      <div
                        key={idx}
                        className="rounded border border-zinc-800 bg-[#111113] px-2.5 py-2"
                      >
                        <pre className="overflow-x-auto whitespace-pre-wrap break-words font-mono text-[11px] tabular-nums text-emerald-300">
                          <code>
                            {tool.expression} ={" "}
                            {tool.success
                              ? String(tool.result)
                              : tool.error || "error"}
                          </code>
                        </pre>
                        {tool.source && (
                          <span className="mt-1 inline-block rounded border border-zinc-800 bg-[#09090B] px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                            source: {tool.source}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {(result.verifier_verdict ||
                  result.steps.some((s) => s.node_type === "verifier")) && (() => {
                  const verifierMode =
                    result.verifier_mode ??
                    (result.execution_mode === "simulated" ? "skipped_offline" : "live");
                  if (verifierMode === "not_run") {
                    return null;
                  }
                  if (verifierMode === "failed") {
                    return (
                      <div className="rounded border border-zinc-800 bg-[#111113] px-2.5 py-2 text-[11px] text-zinc-400">
                        The second check could not run because the AI was busy, so this answer was not independently checked.
                      </div>
                    );
                  }
                  if (verifierMode === "skipped_offline") {
                    return (
                      <div className="rounded border border-zinc-800 bg-[#111113] px-2.5 py-2 text-[11px] text-zinc-400">
                        Verification runs only with the live AI.
                      </div>
                    );
                  }
                  const rawVerdict = (result.verifier_verdict || "").trim();
                  const isFail = /^fail\b/i.test(rawVerdict);
                  const reasonText = rawVerdict
                    .replace(/^(?:PASS|FAIL)\s*:\s*/i, "")
                    .trim();
                  const displayVerdict = isFail
                    ? reasonText
                      ? `Second check: Found issues. ${reasonText}`
                      : "Second check: Found issues."
                    : reasonText
                      ? `Second check: Passed. ${reasonText}`
                      : "Second check: Passed.";
                  const isLong = displayVerdict.length > 160;
                  return (
                    <div className="rounded border border-violet-500/30 bg-violet-500/[0.07] px-2.5 py-2 text-[11px] text-zinc-300">
                      <p
                        className={`whitespace-pre-wrap break-words leading-relaxed ${
                          isLong && !verdictExpanded ? "line-clamp-3" : ""
                        }`}
                      >
                        <span className="font-semibold text-violet-300">
                          {displayVerdict}
                        </span>
                      </p>
                      {isLong && (
                        <button
                          type="button"
                          onClick={() => setVerdictExpanded((prev) => !prev)}
                          className="mt-1 text-[11px] font-medium text-violet-300 hover:text-violet-200"
                        >
                          {verdictExpanded ? "Show less" : "Show more"}
                        </button>
                      )}
                    </div>
                  );
                })()}

                {result.rag_sources.length === 0 &&
                  result.tool_outputs.length === 0 &&
                  !result.verifier_verdict && (
                    <p className="text-[11px] text-zinc-400">
                      Direct model inference — no external RAG or sandbox tools required.
                    </p>
                  )}
              </div>
              )}
            </div>
              );
            })()}
          </section>
        )}

        {/* Knowledge Base Panel & Uploader (Engineer View) */}
        {!isSimple && (
        <section className="space-y-3 rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-sky-400" />
              <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
                Knowledge Base ({docs.length} indexed)
              </h2>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 transition hover:border-zinc-500 hover:text-white">
              <Upload className="h-3.5 w-3.5 text-sky-400" />
              {uploadingDoc ? "Uploading…" : "Upload .md / .txt"}
              <input
                type="file"
                accept=".md,.txt"
                disabled={uploadingDoc}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  void handleDocUpload(f);
                  e.target.value = "";
                }}
                className="hidden"
              />
            </label>
          </div>

          {docUploadMsg && (
            <div className="rounded-md border border-sky-500/30 bg-sky-500/10 px-3 py-1.5 text-xs text-sky-200">
              {docUploadMsg}
            </div>
          )}

          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const f = e.dataTransfer.files?.[0];
              void handleDocUpload(f);
            }}
            className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4"
          >
            {docs.map((doc) => (
              <div
                key={doc.filename}
                className="flex items-center justify-between rounded-lg border border-zinc-800 bg-[#09090B] px-3 py-2 text-xs"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <FileText className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
                  <span className="truncate font-mono text-zinc-200">
                    {doc.filename}
                  </span>
                </div>
                <span className="ml-2 shrink-0 font-mono text-[10px] text-zinc-400">
                  {doc.chunk_count}c · {doc.char_count}ch
                </span>
              </div>
            ))}
          </div>
        </section>
        )}

        {/* Why This Matters Impact Panel */}
        <ImpactPanel
          telemetry={telemetry}
          benchmark={benchmark}
          onRunBenchmark={() => void handleBenchmark()}
          benchLoading={benchLoading}
        />

        {/* Executive Telemetry & Policy Studio */}
        <TelemetryCharts
          telemetry={telemetry}
          policyHistory={policyHistory}
          routerStatus={routerStatus}
          benchmark={benchmark}
          benchmarkError={benchmarkError}
          onRetryBenchmark={() => void handleBenchmark()}
          onResetPolicy={handleResetPolicy}
          resettingPolicy={resettingPolicy}
          policyError={policyError}
          onTrainRouter={handleTrainRouter}
          trainingRouter={trainingRouter}
        />
      </main>

      <footer className="border-t border-zinc-800/80 bg-[#09090B] py-4">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 text-xs text-zinc-400">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium text-zinc-300">
              SNH&apos;26 · AI Track · SNH-AI-02
            </span>
            <span>·</span>
            <span className="font-mono text-zinc-400">NeuroRoute</span>
          </div>
          <div className="flex flex-wrap items-center gap-3 font-mono text-[11px]">
            <a
              href="https://github.com/Devam9999/neuroroute"
              target="_blank"
              rel="noreferrer"
              className="text-zinc-300 underline decoration-zinc-700 underline-offset-4 hover:text-white"
            >
              GitHub
            </a>
            <a
              href={`${process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "https://neuroroute-8u3o.onrender.com"}/docs`}
              target="_blank"
              rel="noreferrer"
              className="text-zinc-300 underline decoration-zinc-700 underline-offset-4 hover:text-white"
            >
              API Docs
            </a>
            <span
              className={`rounded border px-2 py-0.5 ${
                health?.mode === "degraded"
                  ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
                  : (health?.mode ?? result?.execution_mode) === "live"
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : "border-zinc-700 bg-zinc-900 text-zinc-300"
              }`}
            >
              mode: {health?.mode ?? result?.execution_mode ?? "simulated"}
            </span>
          </div>
        </div>
      </footer>

      {howItWorksOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          onClick={() => setHowItWorksOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="How NeuroRoute works"
            className="w-full max-w-lg space-y-4 rounded-xl border border-zinc-800 bg-[#111113] p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-zinc-800 pb-3">
              <div className="flex items-center gap-2">
                <Info className="h-4 w-4 text-sky-400" />
                <h2 className="text-sm font-semibold text-zinc-100">
                  How NeuroRoute Works
                </h2>
              </div>
              <button
                type="button"
                aria-label="Close How it works"
                onClick={() => setHowItWorksOpen(false)}
                className="rounded-md p-1 text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <ol className="space-y-2 text-xs text-zinc-300">
              <li>
                <span className="font-semibold text-zinc-100">1. Input &amp; Cache:</span>{" "}
                Checks exact and semantic memory for an instant zero-token answer before calling any model.
              </li>
              <li>
                <span className="font-semibold text-zinc-100">2. Estimator:</span>{" "}
                Scores complexity, risk, RAG signals, and your budget slider to pick an initial pathway.
              </li>
              <li>
                <span className="font-semibold text-zinc-100">3. Pathway / Tools:</span>{" "}
                Executes the fast model, local TF-IDF RAG retrieval, or deep reasoner with the Python AST sandbox.
              </li>
              <li>
                <span className="font-semibold text-zinc-100">4. Confidence Gate:</span>{" "}
                Compares calibrated confidence against the category&apos;s adaptive threshold (default 0.75).
              </li>
              <li>
                <span className="font-semibold text-zinc-100">5. Escalation / Verifier:</span>{" "}
                Upgrades unsure answers to a stronger tier (up to 2 hops) and runs a secondary verifier on high-risk queries.
              </li>
              <li>
                <span className="font-semibold text-zinc-100">6. Output &amp; Trace:</span>{" "}
                Returns the answer, citations, cost/latency savings vs. Fixed Heavy, and persists the trace for replay.
              </li>
            </ol>

            <div className="border-t border-zinc-800 pt-3">
              <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                Route Color Legend
              </div>
              <div className="flex flex-wrap gap-2 font-mono text-[11px]">
                <span className="rounded border border-emerald-500/35 bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                  emerald = fast
                </span>
                <span className="rounded border border-sky-500/35 bg-sky-500/15 px-2 py-0.5 text-sky-300">
                  sky = RAG
                </span>
                <span className="rounded border border-violet-500/35 bg-violet-500/15 px-2 py-0.5 text-violet-300">
                  violet = high-risk
                </span>
                <span className="rounded border border-amber-500/35 bg-amber-500/15 px-2 py-0.5 text-amber-300">
                  amber = escalation
                </span>
              </div>
            </div>
          </div>
        </div>
      )}
      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-4 right-4 z-50 inline-flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-[#111113] px-3.5 py-2 text-xs font-medium text-emerald-300 shadow-lg"
        >
          <Check className="h-3.5 w-3.5" />
          {toastMessage}
        </div>
      )}
    </div>
  );
}
