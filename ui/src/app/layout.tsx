import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

// Le Folio Botanique, self-hosted (OFL shipped beside the files):
// Commissioner carries the text (weights 400-700, variable), Source Code Pro
// carries the measurements, stamps and tokens. No CDN: KNAS is offline.
const commissioner = localFont({
  src: [
    {
      path: "../fonts/commissioner-latin-400-700.woff2",
      weight: "400 700",
      style: "normal",
    },
  ],
  variable: "--font-commissioner",
  display: "swap",
});

const scp = localFont({
  src: [
    {
      path: "../fonts/source-code-pro-latin-400-600.woff2",
      weight: "400 600",
      style: "normal",
    },
  ],
  variable: "--font-scp",
  display: "swap",
});

export const metadata: Metadata = {
  title: "AgentJardinier",
  description:
    "L'agent pilote l'entretien du jardin intérieur : Inventaire, États, Conseils, Boucle.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#F7F3E9" },
    { media: "(prefers-color-scheme: dark)", color: "#1E1B17" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className={`${commissioner.variable} ${scp.variable}`}>
      <body>{children}</body>
    </html>
  );
}
