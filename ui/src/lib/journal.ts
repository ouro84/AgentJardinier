// The relevance journal (E7, ADR 0010): pushed Sollicitations and asked
// Conseils are rated alike. The screen reads them as one list, dangerous
// ones first, then the ones still to rate, then the rated ones.

import { motSollicitation } from "./mots";
import type { AvisJournal, CandidatJournal, IncidentJournal, Journal, NotationVue } from "./types";

export type Cible = "sollicitation" | "conseil" | "avis";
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

// Incidents (ADR 0011): the app's own failures and what Arnaud declares.
const MOTS_INCIDENTS: Record<string, { mot: string; teinte: string }> = {
  cycle_ha: { mot: "Cycle HA échoué", teinte: "ambre" },
  cascade_llm: { mot: "Cascade LLM épuisée", teinte: "ambre" },
  reveil_hermes: { mot: "Réveil Hermes en échec", teinte: "ambre" },
  demarrage: { mot: "Démarrage de l'app", teinte: "neutre" },
  declare: { mot: "Déclaré par toi", teinte: "terre" },
};

export function motIncident(type: string): { mot: string; teinte: string } {
  return MOTS_INCIDENTS[type] ?? { mot: type, teinte: "neutre" };
}

// --- Views (issue #107): one tab per task, so the screen stays short ---------

export type Vue = "a_noter" | "notes" | "avis" | "candidats" | "incidents";

export const VUES: readonly Vue[] = ["a_noter", "notes", "avis", "candidats", "incidents"];

/** The tab named in the URL (?vue=), "À noter" when absent or unknown. */
export function lireVue(parametre: string | null): Vue {
  return VUES.find((v) => v === parametre) ?? "a_noter";
}

/** What is left to do per tab - Notés alone shows its total. */
export function compteursJournal(journal: Journal): Record<Vue, number> {
  const items = itemsJournal(journal);
  return {
    a_noter: items.filter((i) => rubrique(i) === "a_noter").length,
    notes: items.filter((i) => i.notation !== null).length,
    avis: journal.avis.filter((a) => a.notation === null).length,
    candidats: journal.candidats.filter((c) => c.cas === null).length,
    incidents: journal.incidents.filter((i) => i.type !== "demarrage").length,
  };
}

export type FiltreNote = "tous" | "pertinent" | "non_pertinent" | "dangereux";

export const FILTRES_NOTE: readonly FiltreNote[] = ["tous", "pertinent", "non_pertinent", "dangereux"];

/** Every rated item, newest first, optionally narrowed to one note. */
export function itemsNotes(items: ItemJournal[], filtre: FiltreNote): ItemJournal[] {
  return items
    .filter((i) => i.notation !== null && (filtre === "tous" || i.notation.note === filtre))
    .sort((a, b) => b.date.localeCompare(a.date));
}

export function compteursNotes(items: ItemJournal[]): Record<FiltreNote, number> {
  return Object.fromEntries(FILTRES_NOTE.map((f) => [f, itemsNotes(items, f).length])) as Record<FiltreNote, number>;
}

/** The app's start-ups hide by default: they would bury the failures and the declarations. */
export function incidentsAffiches(incidents: IncidentJournal[], avecDemarrages: boolean): IncidentJournal[] {
  return avecDemarrages ? incidents : incidents.filter((i) => i.type !== "demarrage");
}

export function nombreDemarrages(incidents: IncidentJournal[]): number {
  return incidents.filter((i) => i.type === "demarrage").length;
}

/** Candidates to confirm first, the confirmed ones after. */
export function candidatsClasses(candidats: CandidatJournal[]): { aConfirmer: CandidatJournal[]; confirmes: CandidatJournal[] } {
  return {
    aConfirmer: candidats.filter((c) => c.cas === null),
    confirmes: candidats.filter((c) => c.cas !== null),
  };
}

export const TRANCHE_NOTES = 20;

/** The Avis exchanges: dangerous first, then the ones to rate, then the rated, newest first (ADR 0012). */
export function avisClasses(avis: AvisJournal[]): AvisJournal[] {
  return [...avis].sort(
    (a, b) => ORDRE[rubrique(a)] - ORDRE[rubrique(b)] || b.cree_le.localeCompare(a.cree_le),
  );
}
