// E4 hardening (impeccable harden, 2026-11-29): the checks the API would
// refuse, run before sending, and the API refusals translated into French
// messages anchored to their field. Pure functions: the vitest surface.

import { ApiError } from "./api";

export type ChampPlante = "nom" | "zone" | "air_sec" | "air_humide" | "froid" | "chaud" | "humidite_cible";

export type ErreursPlante = Partial<Record<ChampPlante, string>>;

export interface EntreePlante {
  nom: string;
  seuils: Record<"air_sec" | "air_humide" | "froid" | "chaud", string>;
  humiditeCible: string;
  exterieure?: boolean;
  zone?: string;
}

type ChampNombre = Exclude<ChampPlante, "nom" | "zone">;

const MESSAGE_NOM_PRIS =
  "Une plante porte déjà ce nom : il rattache tes Déclarations. Ajoute un repère, par exemple « Pothos du bureau ».";

const MESSAGE_ZONE = "Indique la zone du jardin.";

const EXEMPLES: Record<ChampNombre, number> = {
  air_sec: 40,
  air_humide: 70,
  froid: 12,
  chaud: 30,
  humidite_cible: 65,
};

/** A typed number (French comma accepted); empty = inherited, never dropped silently. */
export function lireNombre(texte: string): { valeur: number | undefined; invalide: boolean } {
  const nettoie = texte.trim().replace(",", ".");
  if (nettoie === "") return { valeur: undefined, invalide: false };
  const valeur = Number(nettoie);
  return Number.isFinite(valeur) ? { valeur, invalide: false } : { valeur: undefined, invalide: true };
}

export function validerPlante(entree: EntreePlante, autresNoms: string[]): ErreursPlante {
  const erreurs: ErreursPlante = {};
  const nom = entree.nom.trim();
  if (nom === "") erreurs.nom = "Donne un nom à la plante.";
  else if (autresNoms.some((autre) => autre.trim().toLowerCase() === nom.toLowerCase())) {
    erreurs.nom = MESSAGE_NOM_PRIS;
  }

  if (entree.exterieure === true && (entree.zone ?? "").trim() === "") erreurs.zone = MESSAGE_ZONE;

  const valeurs: Partial<Record<ChampPlante, number>> = {};
  const lus: [ChampNombre, string][] = [
    ["air_sec", entree.seuils.air_sec],
    ["air_humide", entree.seuils.air_humide],
    ["froid", entree.seuils.froid],
    ["chaud", entree.seuils.chaud],
    ["humidite_cible", entree.humiditeCible],
  ];
  for (const [champ, texte] of lus) {
    const lu = lireNombre(texte);
    if (lu.invalide) erreurs[champ] = `Indique un nombre, par exemple ${EXEMPLES[champ]}.`;
    else if (lu.valeur !== undefined) valeurs[champ] = lu.valeur;
  }

  // Same relations as the inventory loader: only between two typed values.
  if (valeurs.air_sec !== undefined && valeurs.air_humide !== undefined && valeurs.air_sec >= valeurs.air_humide) {
    erreurs.air_humide = `Doit dépasser le seuil Air sec (${valeurs.air_sec}).`;
  }
  if (valeurs.froid !== undefined && valeurs.chaud !== undefined && valeurs.froid >= valeurs.chaud) {
    erreurs.chaud = `Doit dépasser le seuil Froid (${valeurs.froid}).`;
  }
  return erreurs;
}

/** An API refusal or a network failure, said in French, anchored when it can be. */
export function erreurApi(e: unknown): { champ?: ChampPlante; message: string } {
  if (e instanceof ApiError) {
    if (e.status === 409) return { champ: "nom", message: MESSAGE_NOM_PRIS };
    if (e.status === 422 && e.message.includes("air_sec must be below air_humide")) {
      return { champ: "air_humide", message: "Doit dépasser le seuil Air sec." };
    }
    if (e.status === 422 && e.message.includes("froid must be below chaud")) {
      return { champ: "chaud", message: "Doit dépasser le seuil Froid." };
    }
    if (e.status === 422 && e.message.includes("at least one plant")) {
      return { message: "L'Inventaire doit garder au moins une plante." };
    }
    if (e.status === 422) {
      return { message: "Une valeur est refusée par l'Inventaire. Vérifie les champs et réessaie." };
    }
    if (e.status === 404) return { message: "Cette plante n'est plus dans l'Inventaire." };
    if (e.status === 503) {
      return { message: "L'Inventaire n'est pas disponible pour l'instant. Réessaie dans un moment." };
    }
    return { message: "L'enregistrement a échoué. Réessaie." };
  }
  if (e instanceof TypeError) {
    return { message: "L'app ne répond pas. Vérifie ton accès tailnet, puis réessaie." };
  }
  return { message: "L'enregistrement a échoué. Réessaie." };
}
