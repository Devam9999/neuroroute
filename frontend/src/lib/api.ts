import type {
  BenchmarkResponse,
  DocsListResponse,
  DocUploadResponse,
  FeedbackResponse,
  HealthResponse,
  InferRequest,
  InferResponse,
  PolicyHistoryResponse,
  PolicyResetResponse,
  RouterStatusResponse,
  StepTrace,
  TelemetryResponse,
} from "@/types/neuroroute";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

const ADMIN_KEY_STORAGE = "neuroroute_admin_key";
const SESSION_ID_STORAGE = "neuroroute_session_id";
const SHORT_TIMEOUT_MS = 10_000;
const LONG_TIMEOUT_MS = 90_000;

export class ApiError extends Error {
  status?: number;
  rawMessage: string;

  constructor(message: string, rawMessage: string, status?: number) {
    super(message);
    this.name = "ApiError";
    this.rawMessage = rawMessage;
    this.status = status;
  }
}

function mapApiError(err: unknown, status?: number, rawText?: string): ApiError {
  const raw =
    rawText ||
    (err instanceof Error ? err.message : String(err || "Request failed"));
  if (status === 401) {
    return new ApiError("Admin key required", raw, status);
  }
  if (status === 429) {
    return new ApiError("Rate limit reached, try again in a minute.", raw, status);
  }
  if (status !== undefined && status >= 500) {
    return new ApiError("Server error. Please retry.", raw, status);
  }
  if (status !== undefined) {
    let friendly = "Request could not be completed. Please check your input.";
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown };
      if (typeof parsed?.detail === "string" && parsed.detail.trim()) {
        friendly = parsed.detail.trim();
      }
    } catch {
      // Keep friendly fallback while preserving raw message
    }
    return new ApiError(friendly, `HTTP ${status}: ${raw}`, status);
  }
  const isNetworkOrAbort =
    (err instanceof DOMException && err.name === "AbortError") ||
    err instanceof TypeError ||
    /failed to fetch|networkerror|aborted|load failed/i.test(raw);
  if (isNetworkOrAbort) {
    return new ApiError(
      "Can't reach the NeuroRoute server. It may be waking up; retrying…",
      raw
    );
  }
  return new ApiError(raw, raw);
}

export function toFriendlyError(
  err: unknown,
  fallback = "Request failed. Please retry."
): { message: string; raw: string } {
  if (err instanceof ApiError) {
    return { message: err.message, raw: err.rawMessage };
  }
  if (err instanceof Error) {
    const mapped = mapApiError(err);
    return { message: mapped.message || fallback, raw: err.message };
  }
  const raw = String(err || fallback);
  return { message: fallback, raw };
}

function generateSessionId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `sess_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

export function getOrCreateSessionId(): string {
  if (typeof window === "undefined") return "";
  const existing = window.sessionStorage.getItem(SESSION_ID_STORAGE);
  if (existing) return existing;
  const fresh = generateSessionId();
  window.sessionStorage.setItem(SESSION_ID_STORAGE, fresh);
  return fresh;
}

export function resetSessionId(): string {
  const fresh = generateSessionId();
  if (typeof window !== "undefined") {
    window.sessionStorage.setItem(SESSION_ID_STORAGE, fresh);
  }
  return fresh;
}

export function getAdminKey(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem(ADMIN_KEY_STORAGE) || "";
}

export function setAdminKey(key: string): void {
  if (typeof window === "undefined") return;
  if (key.trim()) {
    window.localStorage.setItem(ADMIN_KEY_STORAGE, key.trim());
  } else {
    window.localStorage.removeItem(ADMIN_KEY_STORAGE);
  }
}

async function apiFetch<T>(
  path: string,
  init?: RequestInit,
  includeAdminKey = false,
  timeoutMs = SHORT_TIMEOUT_MS
): Promise<T> {
  const adminKey = includeAdminKey ? getAdminKey() : "";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(adminKey ? { "X-Admin-Key": adminKey } : {}),
        ...(init?.headers || {}),
      },
    });
    if (!res.ok) {
      const text = await res.text().catch(() => "");
      throw mapApiError(null, res.status, text || res.statusText);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    throw mapApiError(err);
  } finally {
    clearTimeout(timer);
  }
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/health", { cache: "no-store" }, false, SHORT_TIMEOUT_MS);
}

export function runInference(payload: InferRequest): Promise<InferResponse> {
  return apiFetch<InferResponse>(
    "/api/infer",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    false,
    LONG_TIMEOUT_MS
  );
}

export async function streamInference(
  payload: InferRequest,
  handlers: {
    onStep?: (step: StepTrace) => void;
    onToken?: (token: string) => void;
  }
): Promise<InferResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), LONG_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_BASE}/api/infer/stream`, {
      method: "POST",
      signal: controller.signal,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body) {
      const text = await res.text().catch(() => "");
      throw mapApiError(null, res.status, text || res.statusText);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalResult: InferResponse | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";

      for (const block of blocks) {
        let eventType = "message";
        const dataLines: string[] = [];
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) {
            eventType = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataLines.push(line.slice(5).trim());
          }
        }
        if (dataLines.length === 0) continue;
        const rawData = dataLines.join("\n");
        const parsed = JSON.parse(rawData);
        if (eventType === "step") {
          handlers.onStep?.(parsed as StepTrace);
        } else if (eventType === "token") {
          handlers.onToken?.(String(parsed.token ?? ""));
        } else if (eventType === "result") {
          finalResult = parsed as InferResponse;
        }
      }
    }

    if (!finalResult) {
      throw new Error("Stream ended without a final result event");
    }
    return finalResult;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    throw mapApiError(err);
  } finally {
    clearTimeout(timer);
  }
}

export function fetchTelemetry(): Promise<TelemetryResponse> {
  return apiFetch<TelemetryResponse>("/api/telemetry", { cache: "no-store" }, false, SHORT_TIMEOUT_MS);
}

export function runBenchmark(
  mode: "modeled" | "measured" = "modeled"
): Promise<BenchmarkResponse> {
  return apiFetch<BenchmarkResponse>(
    "/api/benchmark",
    {
      method: "POST",
      body: JSON.stringify({ mode }),
    },
    true,
    LONG_TIMEOUT_MS
  );
}

export function resetPolicy(): Promise<PolicyResetResponse> {
  return apiFetch<PolicyResetResponse>(
    "/api/policy/reset",
    {
      method: "POST",
    },
    true
  );
}

export function fetchPolicyHistory(
  category?: string
): Promise<PolicyHistoryResponse> {
  const qs = category ? `?category=${encodeURIComponent(category)}` : "";
  return apiFetch<PolicyHistoryResponse>(`/api/policy/history${qs}`, {
    cache: "no-store",
  });
}

export function fetchRouterStatus(): Promise<RouterStatusResponse> {
  return apiFetch<RouterStatusResponse>("/api/router/status", {
    cache: "no-store",
  });
}

export function trainRouter(): Promise<RouterStatusResponse> {
  return apiFetch<RouterStatusResponse>(
    "/api/router/train",
    {
      method: "POST",
    },
    true
  );
}

export function submitFeedback(payload: {
  trace_id: string;
  correct: boolean;
  note?: string;
}): Promise<FeedbackResponse> {
  return apiFetch<FeedbackResponse>("/api/feedback", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchDocs(): Promise<DocsListResponse> {
  return apiFetch<DocsListResponse>("/api/docs", { cache: "no-store" });
}

export function fetchTrace(traceId: string): Promise<InferResponse> {
  return apiFetch<InferResponse>(`/api/traces/${encodeURIComponent(traceId)}`, {
    cache: "no-store",
  });
}

export async function uploadDoc(file: File): Promise<DocUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), SHORT_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_BASE}/api/docs/upload`, {
      method: "POST",
      signal: controller.signal,
      body: form,
    });
    if (!res.ok) {
      const text = await res.text().catch(() => "");
      throw mapApiError(null, res.status, text || res.statusText);
    }
    return (await res.json()) as DocUploadResponse;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    throw mapApiError(err);
  } finally {
    clearTimeout(timer);
  }
}
