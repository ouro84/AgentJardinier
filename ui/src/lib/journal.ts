// The relevance journal (E7, ADR 0010): pushed Sollicitations and asked
// Conseils are rated alike. The screen reads them as one list, dangerous
// ones first, then the ones still to rate, then the rated ones.

import { motSollicitation } from "./mots";
import type { Journal, NotationVue } from "./types";

export type Cible = "sollicitation" | "conseil";
export type Rubrique = "dangereux" | "a_noter" | "notee";

export interface ItemJournal {
  cible: Cible;
  id: number;
  ref: string;
  etiquette: string;
  teinte: string;
  plante: string | null;
  texte: string;
  date: string;
  notation: NotationVue | null;
}

const TEINTES: Record<string, string> = {
  alerte_etat: "ambre",
  retard: "retard",
  consigne_meteo: "bleu",
  guidance: "terre",
  recap: "ok",
};

export function rubrique(item: { notation: NotationVue | null }): Rubrique {
  if (item.notation === null) return "a_noter";
  return item.notation.note === "dangereux" ? "dangereux" : "notee";
}

const ORDRE: Record<Rubrique, number> = { dangereux: 0, a_noter: 1, notee: 2 };

export function itemsJournal(journal: Journal): ItemJournal[] {
  const items: ItemJournal[] = [
    ...journal.sollicitations.map((s) => ({
      cible: "sollicitation" as const,
      id: s.id,
      ref: s.ref,
      etiquette: motSollicitation(s.type),
      teinte: TEINTES[s.type] ?? "neutre",
      plante: s.plante,
      texte: s.texte,
      date: s.envoyee_le,
      notation: s.notation,
    })),
    ...journal.conseils.map((c) => ({
      cible: "conseil" as const,
      id: c.id,
      ref: c.ref,
      etiquette: "Conseil demandé",
      teinte: "neutre",
      plante: c.plante,
      texte: c.texte,
      date: c.horodatage,
      notation: c.notation,
    })),
  ];
  return items.sort(
    (a, b) => ORDRE[rubrique(a)] - ORDRE[rubrique(b)] || b.date.localeCompare(a.date),
  );
}

const MOTS_NOTES: Record<string, string> = {
  pertinent: "Noté pertinent",
  non_pertinent: "Noté non pertinent",
  dangereux: "Noté dangereux",
};

export function motNote(note: string): string {
  return MOTS_NOTES[note] ?? note;
}

const MOTS_FAMILLES: Record<string, string> = {
  climat: "Climat",
  entretien: "Entretien",
  lumiere: "Lumière",
  saison: "Saison",
  meteo: "Météo",
};

export function motFamille(famille: string): string {
  return MOTS_FAMILLES[famille] ?? famille;
}
