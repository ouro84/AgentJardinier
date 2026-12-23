// Add-by-photo flow (issue #21 PR C, shape brief validated 2026-11-29):
// the pure parts, tested with vitest.

import type { PlantInput } from "./types";

const COTE_MAX = 1024;

/** The photo's size once its long side is brought down to 1024 px (never up). */
export function dimensionsReduites(largeur: number, hauteur: number, max: number = COTE_MAX) {
  const echelle = Math.min(1, max / Math.max(largeur, hauteur));
  return { largeur: Math.round(largeur * echelle), hauteur: Math.round(hauteur * echelle) };
}

function pris(nom: string, nomsPris: string[]): boolean {
  const cle = nom.trim().toLowerCase();
  return nomsPris.some((autre) => autre.trim().toLowerCase() === cle);
}

/** A unique name for the new plant: the common name, then with its room, then numbered. */
export function nomSuggere(nomCourant: string, nomsPris: string[], libellePiece: string): string {
  const base = nomCourant.trim().charAt(0).toUpperCase() + nomCourant.trim().slice(1);
  if (!pris(base, nomsPris)) return base;
  const avecPiece = `${base} (${libellePiece})`;
  if (!pris(avecPiece, nomsPris)) return avecPiece;
  let rang = 2;
  while (pris(`${base} ${rang}`, nomsPris)) rang += 1;
  return `${base} ${rang}`;
}

/** The model's confidence in words: a percentage would promise a precision it lacks. */
export function motConfiance(confiance: number | null): string | null {
  if (confiance === null) return null;
  if (confiance >= 0.8) return "très probable";
  if (confiance >= 0.5) return "probable";
  return "possible";
}

/** The room of the last plant added, else the first measured room. */
export function pieceParDefaut(pieces: { entity_id: string }[], plantes: { piece: string }[]): string {
  const derniere = plantes.length > 0 ? plantes[plantes.length - 1].piece : null;
  if (derniere !== null && pieces.some((p) => p.entity_id === derniere)) return derniere;
  return pieces[0]?.entity_id ?? "";
}

export interface DetailsPlante {
  emplacement: string;
  pot: string;
  potMatiere: string;
  substrat: string;
  dateAcquisition: string;
  note: string;
}

export const DETAILS_VIDES: DetailsPlante = {
  emplacement: "",
  pot: "",
  potMatiere: "",
  substrat: "",
  dateAcquisition: "",
  note: "",
};

/** The optional details of the "Plus de détails" block: an empty field is left out of the payload. */
export function detailsEnvoyes(d: DetailsPlante): Partial<PlantInput> {
  const texte = (valeur: string) => valeur.trim();
  return {
    ...(texte(d.emplacement) === "" ? {} : { emplacement: texte(d.emplacement) }),
    ...(texte(d.pot) === "" ? {} : { pot: texte(d.pot) }),
    ...(d.potMatiere === "" ? {} : { pot_matiere: d.potMatiere as PlantInput["pot_matiere"] }),
    ...(texte(d.substrat) === "" ? {} : { substrat: texte(d.substrat) }),
    ...(d.dateAcquisition === "" ? {} : { date_acquisition: d.dateAcquisition }),
    ...(texte(d.note) === "" ? {} : { note: texte(d.note) }),
  };
}

export interface ExterieurPlante {
  zone: string;
  mode: string;
  hivernage: string;
  pieceHiver: string;
}

export const EXTERIEUR_VIDES: ExterieurPlante = {
  zone: "",
  mode: "",
  hivernage: "",
  pieceHiver: "",
};

/** The outdoor block (ADR 0014): an empty field is left out; the zone only goes with an outdoor room. */
export function exterieurEnvoyes(e: ExterieurPlante, dehors: boolean): Partial<PlantInput> {
  return {
    ...(dehors && e.zone !== "" ? { zone: e.zone } : {}),
    ...(e.mode === "" ? {} : { mode: e.mode as PlantInput["mode"] }),
    ...(e.hivernage === "" ? {} : { hivernage: e.hivernage as PlantInput["hivernage"] }),
    ...(e.hivernage === "rentrer" && e.pieceHiver !== "" ? { piece_hiver: e.pieceHiver } : {}),
  };
}
