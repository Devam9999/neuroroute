export type RoutePath = "fast" | "moderate" | "high_risk";
export type ComplexityLabel = "low" | "medium" | "high";
export type ExecutionMode = "live" | "simulated" | "mixed";
export type AnswerSource = "live_model" | "built_in_engine";
export type VerifierMode = "live" | "failed" | "not_run" | "skipped_offline";
export type AnswerCompleteness = "complete" | "partial";

export interface ChatMessage {
  role: string;
  content: string;
}

export interface InferRequest {
  query: string;
  budget_preference: number;
  force_simulation?: boolean;
  hallucination_check?: boolean;
  max_cost_usd?: number | null;
  max_latency_ms?: number | null;
  session_id?: string | null;
  history?: ChatMessage[] | null;
  response_schema?: Record<string, unknown> | null;
}

export interface StepTrace {
  step_id: string;
  name: string;
  node_type: string;
  tier: string;
  status: "completed" | "escalated" | "skipped" | "failed" | "capped";
  latency_ms: number;
  tokens_used: number;
  cost_usd: number;
  timestamp_ms: number;
  detail: string;
}

export interface RagSource {
  doc_id: string;
  title: string;
  score: number;
  snippet: string;
}

export interface ToolOutput {
  tool: string;
  expression: string;
  result: unknown;
  success: boolean;
  error: string | null;
  source?: "extracted" | "translated" | null;
}

export interface BaselineComparison {
  fixed_heavy_pipeline: string;
  fixed_heavy_latency_ms: number;
  fixed_heavy_cost_usd: number;
  latency_saved_ms: number;
  latency_saved_pct: number;
  cost_saved_usd: number;
  cost_saved_pct: number;
  basis?: "measured" | "estimated";
  baseline_sample_count?: number | null;
}

export interface ComplexitySummary {
  complexity_score: number;
  risk_score: number;
  complexity_level: ComplexityLabel;
  pathway: RoutePath;
  allocated_budget: string;
  reasoning: string;
  signals: string[];
}

export interface InferResponse {
  trace_id: string;
  query: string;
  execution_mode: ExecutionMode;
  fallback_reason: string | null;
  answer: string;
  route: RoutePath;
  initial_route: RoutePath;
  route_path?: string[];
  complexity: ComplexitySummary;
  confidence: number;
  confidence_method?: string;
  escalated: boolean;
  budget_capped?: boolean;
  escalation_reason: string | null;
  total_latency_ms: number;
  total_cost_usd: number;
  tokens_used: number;
  prompt_tokens: number;
  completion_tokens: number;
  steps: StepTrace[];
  rag_sources: RagSource[];
  tool_outputs: ToolOutput[];
  verifier_verdict: string | null;
  verified?: boolean;
  verifier_mode?: VerifierMode;
  answer_source?: AnswerSource;
  answer_model?: string | null;
  fallback_steps?: string[];
  answer_completeness?: AnswerCompleteness;
  offline_source?: string | null;
  story?: string[];
  cache_hit?: boolean;
  cache_type?: "exact" | "semantic" | null;
  cache_similarity?: number | null;
  cached_query?: string | null;
  policy_category?: string | null;
  promoted_by_policy?: boolean;
  active_threshold?: number;
  baseline_comparison: BaselineComparison;
  created_at: string;
}

export interface HealthResponse {
  status: "ok";
  mode: "live" | "degraded" | "simulated";
  gemini_configured: boolean;
  default_mode: ExecutionMode;
  db_ready: boolean;
  knowledge_docs_count: number;
  last_live_success_at?: string | null;
  last_live_error?: string | null;
  live_calls?: number;
  live_failures?: number;
  model_probes?: Record<string, string> | null;
  tiers_identical?: boolean;
  model_display_names?: Record<string, string>;
  version: string;
}

export interface TraceRecord {
  id: string;
  timestamp: string;
  query: string;
  route: RoutePath;
  complexity: number;
  confidence: number;
  confidence_method?: string;
  escalated: boolean;
  total_latency_ms: number;
  total_cost_usd: number;
  tokens_used: number;
  cache_hit?: boolean;
  steps: StepTrace[];
  baseline_comparison: BaselineComparison;
}

export interface PolicyCategoryStats {
  category: "simple" | "rag_policy" | "math_logic" | "ambiguous";
  total_runs: number;
  escalations: number;
  escalation_rate: number;
  dynamic_threshold: number;
  rated_count?: number;
  correct_count?: number;
  user_accuracy?: number | null;
  updated_at: string;
}

export interface FeedbackResponse {
  status: "ok";
  trace_id: string;
  category: string;
  correct: boolean;
  new_threshold: number;
  user_accuracy: number | null;
}

export interface PolicyResetResponse {
  status: "ok";
  policies: PolicyCategoryStats[];
}

export interface PolicyHistoryEntry {
  id: number;
  category: "simple" | "rag_policy" | "math_logic" | "ambiguous";
  threshold: number;
  reason: string;
  created_at: string;
}

export interface PolicyHistoryResponse {
  history: PolicyHistoryEntry[];
}

export interface RouterStatusResponse {
  trained: boolean;
  samples: number;
  accuracy_cv: number;
  confusion_matrix: number[][];
  labels: string[];
  version: string;
  trained_at: string | null;
}

export interface LatestBenchmark {
  run_at: string;
  total_queries: number;
  accuracy_pct: number;
  route_breakdown: Record<string, number>;
  neuroroute_total_cost_usd: number;
  fixed_total_cost_usd: number;
  neuroroute_avg_latency_ms: number;
  fixed_avg_latency_ms: number;
  cost_saved_pct: number;
  latency_saved_pct: number;
  escalation_rate: number;
}

export interface TelemetryResponse {
  total_requests: number;
  cache_hits?: number;
  avg_latency_ms: number;
  total_cost_usd: number;
  baseline_cost_usd: number;
  cost_saved_pct: number;
  latency_saved_pct: number;
  escalation_rate: number;
  route_breakdown: Record<string, number>;
  learned_policies?: PolicyCategoryStats[];
  recent_traces: TraceRecord[];
  latest_benchmark?: LatestBenchmark | null;
  benchmark_size?: number;
  benchmark_categories?: Record<string, number>;
}

export interface BenchmarkQueryResult {
  query: string;
  category: "easy" | "rag" | "high_risk" | "escalation";
  initial_route: RoutePath;
  route: RoutePath;
  complexity: number;
  confidence: number;
  confidence_method?: string;
  escalated: boolean;
  neuroroute_latency_ms: number;
  fixed_heavy_latency_ms: number;
  latency_saved_pct: number;
  neuroroute_cost_usd: number;
  fixed_heavy_cost_usd: number;
  cost_saved_pct: number;
  tokens_used: number;
  passed?: boolean;
  check_detail?: string;
  heavy_answer?: string | null;
}

export interface BenchmarkResponse {
  run_id: string;
  execution_mode: ExecutionMode;
  measured?: boolean;
  answer_agreement_pct?: number | null;
  total_queries: number;
  accuracy_pct?: number;
  neuroroute_avg_latency_ms: number;
  fixed_avg_latency_ms: number;
  latency_saved_pct: number;
  neuroroute_total_cost_usd: number;
  fixed_total_cost_usd: number;
  cost_saved_pct: number;
  escalation_rate: number;
  route_breakdown: Record<string, number>;
  results: BenchmarkQueryResult[];
  created_at: string;
}

export interface DocInfo {
  filename: string;
  size_bytes: number;
  char_count: number;
  chunk_count: number;
}

export interface DocsListResponse {
  docs: DocInfo[];
}

export interface DocUploadResponse {
  status: "ok";
  doc: DocInfo;
  total_docs: number;
}
