// Botanical line drawings, one per Inventaire species with a generic
// fallback (DA v3: drawn inside the white Stitch tile, offline). The stroke
// is the ink token (it flips in dark), the leaf fill carries the État via
// --feuille, the pot is terracotta. A generated species image (aquarelle or
// photo) replaces the drawing once it exists; the drawing is the fallback.

"use client";

import { useImageEspece } from "./ImageEspece";

function Phlebodium() {
  // Fougère : trois frondes arquées sortant d'une couronne basse.
  return (
    <>
      <path d="M24 36C20 26 12 20 6 18C8 24 16 30 24 36Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 36C28 26 36 20 42 18C40 24 32 30 24 36Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 36C22 26 20 16 24 8C28 16 26 26 24 36Z" style={{ fill: "var(--feuille)" }} />
    </>
  );
}

function Codiaeum() {
  // Croton : feuilles oblongues dressées, deux paires + un rameau haut.
  return (
    <>
      <path d="M24 30V14" />
      <path d="M24 26C19 25 15 21 15 15C21 16 24 20 24 26Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 26C29 25 33 21 33 15C27 16 24 20 24 26Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 18C20 17 17 13 17 8C22 9 24 13 24 18Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 18C28 17 31 13 31 8C26 9 24 13 24 18Z" style={{ fill: "var(--feuille)" }} />
    </>
  );
}

function Epipremnum() {
  // Pothos : tige retombante et feuilles en cœur.
  return (
    <>
      <path d="M15 8C15 18 17 26 23 30C27 33 31 34 34 34" />
      <path
        d="M20 14C18 11 14 12 14 15.5C14 18 17 20 20 23C23 20 26 18 26 15.5C26 12 22 11 20 14Z"
        style={{ fill: "var(--feuille)" }}
      />
      <path
        d="M25 24C23 21 19 22 19 25.5C19 28 22 30 25 33C28 30 31 28 31 25.5C31 22 27 21 25 24Z"
        style={{ fill: "var(--feuille)" }}
      />
    </>
  );
}

function Zamioculcas() {
  // ZZ : tiges dressées, folioles opposées en ovale pointu.
  return (
    <>
      <path d="M24 36V10" />
      <path d="M17 36V20" />
      <path d="M31 36V22" />
      <path d="M24 18C21 17 19 14 20 11C23 12 24 15 24 18Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 18C27 17 29 14 28 11C25 12 24 15 24 18Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 26C21 25 19 22 20 19C23 20 24 23 24 26Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 26C27 25 29 22 28 19C25 20 24 23 24 26Z" style={{ fill: "var(--feuille)" }} />
      <path d="M17 26C14 25 12 22 13 19C16 20 17 23 17 26Z" style={{ fill: "var(--feuille)" }} />
      <path d="M17 33C14 32 12 29 13 26C16 27 17 30 17 33Z" style={{ fill: "var(--feuille)" }} />
      <path d="M31 28C28 27 26 24 27 21C30 22 31 25 31 28Z" style={{ fill: "var(--feuille)" }} />
      <path d="M31 34C28 33 26 30 27 27C30 28 31 31 31 34Z" style={{ fill: "var(--feuille)" }} />
    </>
  );
}

function Kalanchoe() {
  // Kalanchoé : feuilles charnues basses + grappe de fleurs (orange).
  return (
    <>
      <path d="M24 34V18" />
      <path d="M24 34C18 34 13 30 12 24C18 24 23 27 24 34Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 34C30 34 35 30 36 24C30 24 25 27 24 34Z" style={{ fill: "var(--feuille)" }} />
      <circle cx="20" cy="13" r="3" fill="var(--orange)" />
      <circle cx="26" cy="10" r="3" fill="var(--orange)" />
      <circle cx="30" cy="15" r="3" fill="var(--orange)" />
      <circle cx="24" cy="16" r="3" fill="var(--orange)" />
    </>
  );
}

function Generique() {
  // Silhouette générique : deux feuilles + tige.
  return (
    <>
      <path d="M24 34V12" />
      <path d="M24 20C17 19 12 14 12 6C20 8 24 13 24 20Z" style={{ fill: "var(--feuille)" }} />
      <path d="M24 20C31 19 36 14 36 6C28 8 24 13 24 20Z" style={{ fill: "var(--feuille)" }} />
    </>
  );
}

const POT = <path d="M13 34H35L31.5 46H16.5Z" fill="var(--terre-fond)" stroke="var(--terre)" />;

const ESPECES: Record<string, () => React.JSX.Element> = {
  phlebodium: Phlebodium,
  codiaeum: Codiaeum,
  epipremnum: Epipremnum,
  zamioculcas: Zamioculcas,
  kalanchoe: Kalanchoe,
};

function cleEspeces(espece: string): string {
  const mot = espece.toLowerCase().split(" ")[0] ?? "";
  return mot in ESPECES ? mot : "generique";
}

export function Miniature({ espece, feuille }: { espece: string; feuille?: string }) {
  const Dessin = ESPECES[cleEspeces(espece)] ?? Generique;
  return (
    <svg
      className="mini"
      viewBox="0 0 48 48"
      aria-hidden="true"
      style={feuille !== undefined ? ({ "--feuille": feuille } as React.CSSProperties) : undefined}
    >
      <g fill="none" stroke="var(--encre)" strokeWidth="1.3" strokeLinejoin="round" strokeLinecap="round">
        <Dessin />
        {POT}
      </g>
    </svg>
  );
}

export function Illustration({
  espece,
  feuille,
  illustration,
}: {
  espece: string;
  feuille?: string;
  illustration?: { cle: string; styles: string[] };
}) {
  // The generated image when there is one; the built-in SVG (leaf tinted by
  // the État) stays as the fallback.
  const url = useImageEspece(illustration ?? { cle: "", styles: [] });
  return (
    <span className="illustration">
      {url !== null ? (
        // eslint-disable-next-line @next/next/no-img-element -- blob URL, no optimisation possible
        <img src={url} alt="" />
      ) : (
        <Miniature espece={espece} feuille={feuille} />
      )}
    </span>
  );
}
