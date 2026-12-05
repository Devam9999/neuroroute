import type {
  BenchmarkResponse,
  HealthResponse,
  InferRequest,
  InferResponse,
  PolicyHistoryResponse,
  PolicyResetResponse,
  RouterStatusResponse,
  TelemetryResponse,
} from "@/types/neuroroute";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

const ADMIN_KEY_STORAGE = "neuroroute_admin_key";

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
  includeAdminKey = false
): Promise<T> {
  const adminKey = includeAdminKey ? getAdminKey() : "";
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(adminKey ? { "X-Admin-Key": adminKey } : {}),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return (await res.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/health", { cache: "no-store" });
}

export function runInference(payload: InferRequest): Promise<InferResponse> {
  return apiFetch<InferResponse>("/api/infer", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchTelemetry(): Promise<TelemetryResponse> {
  return apiFetch<TelemetryResponse>("/api/telemetry", { cache: "no-store" });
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
    true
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
