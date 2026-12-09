// Per-device choice of the illustration style (aquarelle or photo), kept in
// localStorage: the server always generates both, no account or server state.

import { useSyncExternalStore } from "react";

export type StyleImage = "aquarelle" | "photo";

export const STYLES_IMAGE: { valeur: StyleImage; libelle: string }[] = [
  { valeur: "aquarelle", libelle: "Aquarelle" },
  { valeur: "photo", libelle: "Photo" },
];

const CLE = "agentjardinier.style-images";
const EVENEMENT = "agentjardinier:style-images";

export function lireStyle(): StyleImage {
  if (typeof window === "undefined") return "aquarelle";
  return window.localStorage.getItem(CLE) === "photo" ? "photo" : "aquarelle";
}

export function memoriserStyle(style: StyleImage): void {
  window.localStorage.setItem(CLE, style);
  window.dispatchEvent(new Event(EVENEMENT));
}

function abonner(rappel: () => void): () => void {
  window.addEventListener(EVENEMENT, rappel);
  window.addEventListener("storage", rappel);
  return () => {
    window.removeEventListener(EVENEMENT, rappel);
    window.removeEventListener("storage", rappel);
  };
}

export function useStyleImages(): StyleImage {
  return useSyncExternalStore(abonner, lireStyle, () => "aquarelle");
}

/** The style to show: the chosen one if generated, else the other, else none. */
export function styleAffiche(choisi: StyleImage, disponibles: string[]): StyleImage | null {
  if (disponibles.includes(choisi)) return choisi;
  const autre = STYLES_IMAGE.find((s) => disponibles.includes(s.valeur));
  return autre?.valeur ?? null;
}
