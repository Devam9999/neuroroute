import { ROUTES } from "@/content/explain";
import type { InferResponse } from "@/types/neuroroute";

export function buildDecisionNarrative(result: InferResponse): string {
  const latencySec = (result.total_latency_ms / 1000).toFixed(2);

  if (result.cache_hit) {
    return "⚡ Answered instantly from memory — we saw this same question earlier, so no AI call was needed (₹0, 0 ms).";
  }

  if (result.escalated) {
    const initialPlain = ROUTES[result.initial_route].plain;
    const finalPlain = ROUTES[result.route].plain;
    return `🔄 Started on ${initialPlain}, wasn't confident enough, so we escalated to the ${finalPlain} and double-checked with a calculator. Took ${latencySec}s — slower, so the answer is reliable.`;
  }

  if (result.route === "fast") {
    const costRatio =
      result.total_cost_usd > 0
        ? `${Math.max(
            1,
            Math.round(
              result.baseline_comparison.fixed_heavy_cost_usd /
                result.total_cost_usd
            )
          )}×`
        : "100×";
    return `⚡ Handled by the ${ROUTES.fast.plain} model in ${latencySec}s — about ${costRatio} cheaper than calling the Heavyweight model.`;
  }

  if (result.route === "moderate") {
    const docCount = result.rag_sources.length;
    return `📚 Looked up ${docCount} policy document(s) first, then answered with the ${ROUTES.moderate.plain} model in ${latencySec}s.`;
  }

  return "🧮 Sent straight to the Deep Thinker model with calculator verification because the question looked sensitive or calculation-heavy.";
}
