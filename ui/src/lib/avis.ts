// Avis de l'expert (issue #110, ADR 0012): the pure parts of the dialogue
// screen, tested with vitest.

import { ApiError } from "./api";

export interface ObservationAvis {
  signe: string;
  zone: string;
  certitude: string; // net | probable | incertain
}

// POST /avis and the entries of GET /avis/{fil}.
export interface EchangeAvis {
  id: number;
  fil: string;
  plante: string;
  statut: "avis" | "oriente";
  texte: string;
  certitude: string | null;
  observations: ObservationAvis[] | null;
  photo_lue: boolean;
  echanges_restants: number;
}

export const TITRES_BLOCS = ["Ce que dit la fiche", "Ce que je vois", "Ce que je te propose"] as const;

export interface BlocAvis {
  titre: string | null;
  lignes: string[];
}

function sansMiseEnForme(ligne: string): string {
  return ligne.replace(/^[#*\s]+/, "").replace(/[*:\s]+$/, "");
}

/** The Avis text cut at its three titles; text before the first title keeps a null title. */
export function blocsAvis(texte: string): BlocAvis[] {
  const blocs: BlocAvis[] = [];
  for (const brute of texte.split("\n")) {
    const nettoyee = sansMiseEnForme(brute);
    const titre = TITRES_BLOCS.find((t) => t.toLowerCase() === nettoyee.toLowerCase());
    if (titre !== undefined) {
      blocs.push({ titre, lignes: [] });
      continue;
    }
    if (brute.trim() === "") continue;
    if (blocs.length === 0) blocs.push({ titre: null, lignes: [] });
    blocs[blocs.length - 1].lignes.push(brute.trim());
  }
  return blocs;
}

/** The weakest certitude in words: the model's reading, never a verdict. */
export function motCertitude(certitude: string | null): string | null {
  if (certitude === "net") return "lecture nette";
  if (certitude === "probable") return "lecture probable";
  if (certitude === "incertain") return "lecture incertaine : l'agent ne tranche pas";
  return null;
}

export function messageErreurAvis(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 409) return "Ce fil a atteint ses 5 échanges. Ouvre un nouveau fil.";
    if (e.status === 413) return "La photo est trop lourde. Prends-en une autre.";
    if (e.status === 429) return "Plafond atteint : 10 Avis sur les dernières 24 heures. Reviens plus tard.";
    if (e.status === 503) return "L'expert est indisponible pour l'instant. Réessaie dans un moment.";
    if (e.status === 404) return "Cette plante n'est plus dans l'Inventaire.";
  }
  if (e instanceof TypeError) return "L'app ne répond pas. Vérifie ton accès tailnet.";
  if (e instanceof Error && e.message === "canvas") return "Cette photo n'a pas pu être lue.";
  return "La question n'a pas abouti. Réessaie.";
}

/** The base64 payload of a data URL (the API takes the bare base64). */
export function base64Seul(urlDonnees: string): string {
  const coupe = urlDonnees.indexOf(",");
  return coupe === -1 ? urlDonnees : urlDonnees.slice(coupe + 1);
}
