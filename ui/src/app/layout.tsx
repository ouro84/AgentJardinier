import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

// Rubik, self-hosted (OFL licence shipped beside the files): capitales BD
// et corps, the one face of La Ligne claire.
const rubik = localFont({
  src: [
    { path: "../fonts/rubik-latin-400.woff2", weight: "400", style: "normal" },
    { path: "../fonts/rubik-latin-600.woff2", weight: "600", style: "normal" },
    { path: "../fonts/rubik-latin-700.woff2", weight: "700", style: "normal" },
  ],
  variable: "--font-rubik",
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
  themeColor: "#F7F3E8",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className={rubik.variable}>
      <body>{children}</body>
    </html>
  );
}
