"use client";

import { ArrowDown } from "lucide-react";
import { HERO, ROUTES } from "@/content/explain";

interface HeroSectionProps {
  collapsed: boolean;
  onDismiss: () => void;
  onExpand: () => void;
}

export function HeroSection({
  collapsed,
  onDismiss,
  onExpand,
}: HeroSectionProps) {
  if (collapsed) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-800/90 bg-[#111113] px-4 py-2.5 text-xs text-zinc-300">
        <span className="truncate">{HERO.tagline}</span>
        <button
          type="button"
          onClick={onExpand}
          className="shrink-0 font-medium text-sky-400 underline decoration-sky-500/40 underline-offset-4 hover:text-sky-300"
        >
          What is this?
        </button>
      </div>
    );
  }

  return (
    <section className="rounded-xl border border-zinc-800/90 bg-[#111113] p-4 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.04)]">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 lg:items-center">
        {/* Left column: Problem -> Solution -> Analogy */}
        <div className="space-y-2.5 lg:col-span-7">
          <div>
            <h2 className="text-base font-bold tracking-tight text-zinc-100 sm:text-lg">
              {HERO.title}
            </h2>
            <p className="mt-0.5 text-sm font-medium leading-snug text-emerald-300">
              {HERO.tagline}
            </p>
          </div>

          <p className="text-xs leading-relaxed text-zinc-300">
            {HERO.problem}
          </p>
          <p className="text-xs leading-relaxed text-zinc-300">
            {HERO.solution}
          </p>

          <div className="flex items-start gap-2 rounded-lg border border-zinc-800 bg-[#09090B] px-3 py-2 text-xs italic text-zinc-300">
            <span aria-hidden="true" className="shrink-0 not-italic">
              🏥
            </span>
            <span>{HERO.analogy}</span>
          </div>
        </div>

        {/* Right column: Static 3-lane triage SVG diagram */}
        <div className="rounded-lg border border-zinc-800/80 bg-[#09090B] p-3 lg:col-span-5">
          <svg
            viewBox="0 0 420 205"
            className="h-auto w-full"
            role="img"
            aria-label="Three-lane AI routing diagram with second opinion escalation"
          >
            <defs>
              <marker
                id="hero-arrow-zinc"
                markerWidth="6"
                markerHeight="6"
                refX="5"
                refY="3"
                orient="auto"
              >
                <path d="M0,0 L6,3 L0,6 Z" fill="#71717a" />
              </marker>
              <marker
                id="hero-arrow-amber"
                markerWidth="6"
                markerHeight="6"
                refX="5"
                refY="3"
                orient="auto"
              >
                <path d="M0,0 L6,3 L0,6 Z" fill="#f59e0b" />
              </marker>
            </defs>

            {/* Question bubble */}
            <rect
              x="10"
              y="76"
              width="92"
              height="48"
              rx="10"
              fill="#111113"
              stroke="#3f3f46"
              strokeWidth="1.2"
            />
            <text
              x="56"
              y="97"
              textAnchor="middle"
              fill="#f4f4f5"
              fontSize="11"
              fontWeight="600"
            >
              Question
            </text>
            <text
              x="56"
              y="113"
              textAnchor="middle"
              fill="#a1a1aa"
              fontSize="10"
            >
              Triage desk
            </text>

            {/* Split connectors */}
            <path
              d="M102,92 C125,92 125,34 150,34"
              fill="none"
              stroke="#71717a"
              strokeWidth="1.2"
              markerEnd="url(#hero-arrow-zinc)"
            />
            <path
              d="M102,100 L150,100"
              fill="none"
              stroke="#71717a"
              strokeWidth="1.2"
              markerEnd="url(#hero-arrow-zinc)"
            />
            <path
              d="M102,108 C125,108 125,166 150,166"
              fill="none"
              stroke="#71717a"
              strokeWidth="1.2"
              markerEnd="url(#hero-arrow-zinc)"
            />

            {/* Lane 1: Fast */}
            <rect
              x="154"
              y="12"
              width="196"
              height="44"
              rx="8"
              fill="#052e16"
              fillOpacity="0.45"
              stroke="#10b981"
              strokeOpacity="0.55"
              strokeWidth="1.2"
            />
            <text
              x="166"
              y="32"
              fill="#6ee7b7"
              fontSize="12"
              fontWeight="600"
            >
              {ROUTES.fast.emoji} {ROUTES.fast.plain}
            </text>
            <text x="166" y="47" fill="#a7f3d0" fontSize="10">
              🪙
            </text>

            {/* Lane 2: Moderate / RAG */}
            <rect
              x="154"
              y="78"
              width="196"
              height="44"
              rx="8"
              fill="#082f49"
              fillOpacity="0.45"
              stroke="#0ea5e9"
              strokeOpacity="0.55"
              strokeWidth="1.2"
            />
            <text
              x="166"
              y="98"
              fill="#7dd3fc"
              fontSize="12"
              fontWeight="600"
            >
              {ROUTES.moderate.emoji} {ROUTES.moderate.plain}
            </text>
            <text x="166" y="113" fill="#bae6fd" fontSize="10">
              🪙🪙
            </text>

            {/* Lane 3: High-Risk */}
            <rect
              x="154"
              y="144"
              width="196"
              height="44"
              rx="8"
              fill="#2e1065"
              fillOpacity="0.45"
              stroke="#8b5cf6"
              strokeOpacity="0.55"
              strokeWidth="1.2"
            />
            <text
              x="166"
              y="164"
              fill="#c4b5fd"
              fontSize="12"
              fontWeight="600"
            >
              {ROUTES.high_risk.emoji} {ROUTES.high_risk.plain}
            </text>
            <text x="166" y="179" fill="#ddd6fe" fontSize="10">
              🪙🪙🪙🪙
            </text>

            {/* Dashed second-opinion arrow from fast/moderate to high_risk */}
            <path
              d="M350,34 C382,34 382,166 354,166"
              fill="none"
              stroke="#f59e0b"
              strokeWidth="1.4"
              strokeDasharray="4 3"
              markerEnd="url(#hero-arrow-amber)"
            />
            <path
              d="M350,100 C372,100 372,158 354,162"
              fill="none"
              stroke="#f59e0b"
              strokeWidth="1.4"
              strokeDasharray="4 3"
            />
            <text
              x="396"
              y="102"
              textAnchor="middle"
              fill="#fbbf24"
              fontSize="9"
              fontWeight="600"
              transform="rotate(90 396 102)"
            >
              second opinion
            </text>
          </svg>
        </div>
      </div>

      {/* Bottom CTA & Dismiss */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-800/80 pt-2.5 text-xs">
        <span className="inline-flex items-center gap-1.5 font-medium text-emerald-300">
          <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
          {HERO.cta}
        </span>
        <button
          type="button"
          onClick={onDismiss}
          className="text-zinc-400 underline decoration-zinc-700 underline-offset-4 hover:text-zinc-200"
        >
          Got it, hide intro
        </button>
      </div>
    </section>
  );
}
