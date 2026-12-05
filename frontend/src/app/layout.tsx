import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NeuroRoute — AI Systems Observability Console",
  description:
    "Self-optimizing AI inference routing, confidence-gated escalation, and baseline telemetry.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#09090B] text-zinc-100 antialiased selection:bg-emerald-500/20 selection:text-emerald-200">
        {children}
      </body>
    </html>
  );
}
