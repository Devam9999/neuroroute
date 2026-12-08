import type { Metadata } from "next";
import "./globals.css";

const SITE_TITLE = "NeuroRoute — AI Systems Observability Console";
const SITE_DESCRIPTION =
  "Routes each query to the cheapest model that can answer it, checks confidence, verifies with tools, and escalates when unsure.";

export const metadata: Metadata = {
  metadataBase: new URL("https://neuroroute-virid.vercel.app"),
  title: SITE_TITLE,
  description: SITE_DESCRIPTION,
  icons: {
    icon: "/favicon.svg",
  },
  alternates: {
    canonical: "https://neuroroute-virid.vercel.app",
  },
  openGraph: {
    title: SITE_TITLE,
    description: SITE_DESCRIPTION,
    url: "https://neuroroute-virid.vercel.app",
    images: ["/og.png"],
  },
  twitter: {
    card: "summary_large_image",
    title: SITE_TITLE,
    description: SITE_DESCRIPTION,
    images: ["/og.png"],
  },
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
