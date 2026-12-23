import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import { Header } from "@/components/header";
import { Providers } from "@/components/providers";
import { APP_NAME, APP_TAGLINE } from "@/lib/config";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: `${APP_NAME} — ${APP_TAGLINE}`,
  description:
    "Local-first deterministic energy billing, IS 15959 meter anomaly detection, ToD scheduling, and solar ROI with radical provenance.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0f9d76",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="min-h-screen font-sans antialiased">
        <Providers>
          <Header />
          <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
          <footer className="mx-auto max-w-7xl px-4 pb-16 pt-8 text-xs text-zinc-500">
            {APP_NAME} runs local-first on SQLite WAL with deterministic Python math. Sample tariff
            packs are synthetic placeholders (<code>isPlaceholderSample: true</code>).
          </footer>
        </Providers>
      </body>
    </html>
  );
}
