import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

// Herbier & précision domotique (DA v3), self-hosted (OFL shipped beside
// the files): Crimson Pro carries the botanical titles, plant names and
// species italics; Commissioner the interface; Source Code Pro the
// measurements. No CDN: the KNAS serves offline.
const crimson = localFont({
  src: [
    { path: "../fonts/crimson-pro-latin-200-900.woff2", weight: "200 900", style: "normal" },
    { path: "../fonts/crimson-pro-latin-200-900-italic.woff2", weight: "200 900", style: "italic" },
  ],
  variable: "--font-crimson",
  display: "swap",
});

const commissioner = localFont({
  src: [{ path: "../fonts/commissioner-latin-400-700.woff2", weight: "400 700", style: "normal" }],
  variable: "--font-commissioner",
  display: "swap",
});

const scp = localFont({
  src: [{ path: "../fonts/source-code-pro-latin-400-600.woff2", weight: "400 600", style: "normal" }],
  variable: "--font-scp",
  display: "swap",
});

export const metadata: Metadata = {
  title: "AgentJardinier",
  description:
    "L'agent pilote l'entretien du jardin intérieur : Tableau de bord, Inventaire, États, Conseils, Boucle.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#FBFBF9" },
    { media: "(prefers-color-scheme: dark)", color: "#131715" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className={`${crimson.variable} ${commissioner.variable} ${scp.variable}`}>
      <body>{children}</body>
    </html>
  );
}
