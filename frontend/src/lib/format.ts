import { L, USD_TO_INR, type LabelMode } from "@/content/explain";
import type { RoutePath } from "@/types/neuroroute";

export { USD_TO_INR };

export function fmtTime(ms: number, mode: LabelMode): string {
  if (mode === "engineer") {
    return `${ms.toFixed(1)} ms`;
  }
  const sec = ms / 1000;
  if (sec < 1) {
    return `${sec.toFixed(2)} s`;
  }
  return `${sec.toFixed(1)} s`;
}

export function fmtMoney(usd: number, mode: LabelMode): string {
  if (mode === "engineer") {
    return `$${usd.toFixed(6)}`;
  }
  const inr = usd * USD_TO_INR;
  if (inr === 0) {
    return "₹0";
  }
  if (Math.abs(inr) < 1) {
    return `₹${Number(inr.toPrecision(2))}`;
  }
  return `₹${new Intl.NumberFormat("en-IN", {
    maximumFractionDigits: Math.abs(inr) >= 100 ? 0 : 2,
  }).format(inr)}`;
}

export function fmtPct(x: number): string {
  return `${Math.round(x)}%`;
}

export function fmtConfidence(c: number, mode: LabelMode): string {
  if (mode === "engineer") {
    return `conf ${c.toFixed(2)}`;
  }
  const pct = Math.round(c * 100);
  if (c >= 0.9) return `Very sure (${pct}%)`;
  if (c >= 0.75) return `Sure (${pct}%)`;
  if (c >= 0.5) return `Unsure (${pct}%)`;
  return `Guessing (${pct}%)`;
}

export function fmtRoute(route: RoutePath | string, mode: LabelMode): string {
  if (route === "fast") return L("routeFast", mode);
  if (route === "moderate") return L("routeModerate", mode);
  if (route === "high_risk") return L("routeHighRisk", mode);
  return route;
}

export function plural(n: number, singular: string, pluralForm: string): string {
  return n === 1 ? singular : pluralForm;
}
