import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NeuroRoute — Self-Optimizing AI Inference",
  description:
    "Dynamic complexity routing, confidence escalation, and cost/latency telemetry for AI inference.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-slate-950 text-slate-100 antialiased">
        {children}
      </body>
    </html>
  );
}
