import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GridPilot — Energy Analytics & Tariff Optimizer",
  description:
    "Local-first deterministic billing, anomaly detection, ToD scheduling, and solar ROI dashboard with radical provenance.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-grid-bg text-slate-100 antialiased">
        {children}
      </body>
    </html>
  );
}
