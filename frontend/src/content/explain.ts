export const USD_TO_INR = 85;

export const HERO = {
  title: "NeuroRoute",
  tagline:
    "Smart routing for AI questions: the right AI for each question, at the lowest cost, with built-in fact-checking.",
  problem:
    'Most apps send every question, even "what is 2 + 2?", to the biggest, most expensive AI model. That wastes money and time. Smaller models are cheaper and faster, but they sometimes make things up.',
  solution:
    "NeuroRoute looks at each question first. Easy questions go to a fast, cheap AI. Questions about company rules get answers from your own documents. Math and risky questions get a powerful AI plus a calculator and a second-opinion check. If the AI is unsure, it automatically asks a stronger one.",
  analogy:
    "Think of a hospital triage desk: a nurse handles simple cases, a specialist handles serious ones, and unclear cases always get a second opinion.",
  cta: "Try a question below and watch where it goes →",
} as const;

export const STAGES = {
  input: {
    plain: "Your question",
    tech: "Input & cache",
    icon: "MessageSquare",
    oneLiner:
      "Checks whether we have answered this exact question before for an instant free reply.",
    what: "We receive your question and check whether we've answered the exact same one before.",
    why: "A repeated question can be answered instantly for free, with no AI call needed.",
  },
  estimator: {
    plain: "Difficulty check",
    tech: "Complexity estimator",
    icon: "Gauge",
    oneLiner:
      "Scores clues like math, company policy terms, and uncertainty to pick the right AI tier.",
    what: 'We look for clues: numbers and math, mentions of company policy, risky words like "financial" or "legal", and signs of uncertainty.',
    why: 'This decides how much "brain power" (and money) the question deserves.',
  },
  pathway: {
    plain: "Chosen route",
    tech: "Pathway / tools",
    icon: "GitBranch",
    oneLiner:
      "Sends your question to Quick answer, Look it up (with docs), or Careful analysis (with calculator).",
    what: "The question goes to one of three routes: ⚡ Quick answer (small AI), 📚 Look it up (AI + your documents), or 🧮 Careful analysis (powerful AI + calculator).",
    why: "Matching the route to the question avoids paying top price for easy questions.",
  },
  gate: {
    plain: "Confidence check",
    tech: "Confidence gate",
    icon: "ShieldCheck",
    oneLiner:
      "Checks how sure the AI is (0%–100%) so shaky guesses do not reach you unchecked.",
    what: "We measure how sure the AI is about its answer, from 0% to 100%. The bar to pass is shown on the node.",
    why: "Small AIs sometimes guess. This check stops a shaky answer from reaching you.",
  },
  escalation: {
    plain: "Second opinion",
    tech: "Escalation / verifier",
    icon: "UserCheck",
    oneLiner:
      "Passes unsure answers to a stronger AI, or runs a separate checker AI on careful-analysis answers.",
    what: "If the AI wasn't sure enough, we automatically pass the question to a stronger AI. Careful-analysis answers are also reviewed by a separate checker AI.",
    why: "You get the cheap answer when it's good enough, and the expensive one only when it's needed.",
  },
  output: {
    plain: "Final answer",
    tech: "Output & trace",
    icon: "CheckCircle2",
    oneLiner:
      "Delivers the answer along with its sources, exact math results, and cost.",
    what: "The answer, plus where it came from (documents, calculator) and what it cost.",
    why: "You can see why you can trust it, instead of just being asked to.",
  },
} as const;

export const ROUTES = {
  fast: {
    emoji: "⚡",
    plain: "Quick answer",
    color: "emerald",
    desc: "Small, fast, cheap AI. For simple facts and everyday questions.",
  },
  moderate: {
    emoji: "📚",
    plain: "Look it up",
    color: "sky",
    desc: "AI that first reads your company's documents and cites them.",
  },
  high_risk: {
    emoji: "🧮",
    plain: "Careful analysis",
    color: "violet",
    desc: "Most powerful AI, plus an exact calculator and a second checker AI.",
  },
} as const;

export const GLOSSARY: Record<string, string> = {
  LLM: "Large Language Model: the kind of AI behind ChatGPT or Gemini that writes text answers.",
  Token:
    "A small chunk of text (about ¾ of a word). AI providers charge per token, so fewer tokens means lower cost.",
  Latency:
    "How long you wait for an answer, in milliseconds (1,000 ms = 1 second).",
  Confidence:
    "How sure the system is that the answer is right, from 0% to 100%.",
  Threshold:
    "The minimum confidence an answer needs to be accepted without a second opinion.",
  Escalation:
    "Automatically passing a question to a stronger AI because the first answer wasn't reliable enough.",
  RAG: "Retrieval-Augmented Generation: the AI looks up your own documents before answering, so it doesn't make things up.",
  Sandbox:
    "A safe, locked-down calculator. The AI writes the math and the calculator computes it exactly, so no arithmetic mistakes.",
  Verifier:
    "A second AI that reviews the first AI's answer, like a proofreader.",
  Cache:
    "A memory of past answers. Asking the same question again costs nothing.",
  Baseline:
    "What it would cost and how long it would take if every question went to the most powerful AI (the usual approach).",
  "Policy learning":
    "The system watches its own results and adjusts its rules automatically. For example, if a type of question keeps needing a second opinion, it starts sending that type straight to the careful route.",
  Hallucination: "When an AI confidently states something false.",
  "Simulated mode":
    "The live AI isn't connected right now, so answers are placeholders that show the flow, not real answers.",
};

export const PRESETS = [
  {
    label: "⚡ A simple fact",
    query: "What is the capital of France?",
    expect: "Should take the Quick answer route: cheap and instant.",
  },
  {
    label: "📚 A company-rule question",
    query: "How many unused leave days can I carry over to next year?",
    expect: "Should look up the leave policy document and cite it.",
  },
  {
    label: "🧮 Money math",
    query:
      "Calculate compound interest on 10000 * (1 + 0.08) ** 5 and verify the result.",
    expect:
      "Should use the calculator for an exact number, then get a second check.",
  },
  {
    label: "🤔 A vague, tricky question",
    query: "Maybe it is unclear whether this edge case should escalate?",
    expect:
      "The quick AI won't be confident, so watch it ask for a second opinion.",
  },
] as const;

export type StageKey = keyof typeof STAGES;
export type RouteKey = keyof typeof ROUTES;
