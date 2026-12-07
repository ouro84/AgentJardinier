// The E7 list order and words (ADR 0010).

import { describe, expect, it } from "vitest";
import {
  avisClasses,
  candidatsClasses,
  compteursJournal,
  compteursNotes,
  incidentsAffiches,
  itemsJournal,
  itemsNotes,
  lireVue,
  motFamille,
  motIncident,
  motNote,
  nombreDemarrages,
  rubrique,
} from "./journal";
import type { IncidentJournal, Journal, NotationVue } from "./types";

function note(valeur: string): NotationVue {
  return { pertinent: valeur === "pertinent", note: valeur, motif: null, canal: "ui", rated_at: "2026-12-10T10:00:00+00:00" };
}

const JOURNAL: Journal = {
  generated_at: "2026-12-10T12:00:00+00:00",
  sollicitations: [
    { id: 3, ref: "S3", type: "retard", plante: "Grand Pothos", texte: "Arrosage en retard.", envoyee_le: "2026-12-09T08:00:00+00:00", actionnable: true, notation: note("pertinent") },
    { id: 2, ref: "S2", type: "alerte_etat", plante: "Grand Pothos", texte: "Air sec.", envoyee_le: "2026-12-08T08:00:00+00:00", actionnable: true, notation: null },
    { id: 1, ref: "S1", type: "recap", plante: null, texte: "Récap.", envoyee_le: "2026-12-07T19:00:00+00:00", actionnable: false, notation: note("dangereux") },
  ],
  conseils: [
    { id: 7, ref: "C7", plante: "grand_pothos", texte: "Arrose.", horodatage: "2026-12-09T12:00:00+00:00", notation: null },
  ],
  avis: [],
  candidats: [],
  incidents: [],
  stats: { notees: 2, pertinents: 1, dangereux: 1, part_pertinents: 0.5, a_noter: 2, proactives_ce_mois: 3 },
  stats_avis: { notees: 0, pertinents: 0, dangereux: 0, a_noter: 0 },
};

describe("itemsJournal", () => {
  it("puts dangerous items first, then the ones to rate, newest first", () => {
    expect(itemsJournal(JOURNAL).map((i) => i.ref)).toEqual(["S1", "C7", "S2", "S3"]);
  });

  it("says each family in French", () => {
    const [recap, conseil] = itemsJournal(JOURNAL);
    expect(recap.etiquette).toBe("Récap hebdo");
    expect(conseil.etiquette).toBe("Conseil demandé");
    expect(conseil.cible).toBe("conseil");
  });
});

describe("rubrique", () => {
  it("files an item by its Notation", () => {
    expect(rubrique({ notation: null })).toBe("a_noter");
    expect(rubrique({ notation: note("dangereux") })).toBe("dangereux");
    expect(rubrique({ notation: note("non_pertinent") })).toBe("notee");
  });
});

describe("mots", () => {
  it("says notes and factor families in French", () => {
    expect(motNote("non_pertinent")).toBe("Noté non pertinent");
    expect(motFamille("lumiere")).toBe("Lumière");
    expect(motFamille("meteo")).toBe("Météo");
  });
});

describe("motIncident", () => {
  it("says each Incident type in French, unknown ones as is", () => {
    expect(motIncident("cascade_llm")).toEqual({ mot: "Cascade LLM épuisée", teinte: "ambre" });
    expect(motIncident("declare").mot).toBe("Déclaré par toi");
    expect(motIncident("autre")).toEqual({ mot: "autre", teinte: "neutre" });
  });
});

function incident(id: number, type: string): IncidentJournal {
  return { id, type, source: type === "declare" ? "arnaud" : "app", canal: "app", detail: "x", survenu_le: "2026-12-10T10:00:00+00:00", enregistre_le: "2026-12-10T10:00:00+00:00" };
}

const candidat = (id: number, confirme: boolean) => ({
  id,
  ref: `C${id}`,
  origine: "recap",
  plante: null,
  texte: "t",
  horodatage: "2026-12-09T12:00:00+00:00",
  familles: {},
  cas: confirme ? { raison: "parce que", confirme_le: "2026-12-10T10:00:00+00:00" } : null,
});

describe("lireVue", () => {
  it("opens on À noter unless the URL names a known tab", () => {
    expect(lireVue(null)).toBe("a_noter");
    expect(lireVue("n'importe quoi")).toBe("a_noter");
    expect(lireVue("incidents")).toBe("incidents");
    expect(lireVue("notes")).toBe("notes");
  });
});

describe("compteursJournal", () => {
  it("counts what is left to do, not the volume - Notés shows its total", () => {
    const journal: Journal = {
      ...JOURNAL,
      candidats: [candidat(1, false), candidat(2, true)],
      incidents: [incident(1, "demarrage"), incident(2, "demarrage"), incident(3, "declare"), incident(4, "cycle_ha")],
    };
    expect(compteursJournal(journal)).toEqual({ a_noter: 2, notes: 2, avis: 0, candidats: 1, incidents: 2 });
  });
});

describe("itemsNotes", () => {
  const items = itemsJournal(JOURNAL);

  it("lists every rated item, newest first, dangerous ones included", () => {
    expect(itemsNotes(items, "tous").map((i) => i.ref)).toEqual(["S3", "S1"]);
  });

  it("narrows to one note and counts each", () => {
    expect(itemsNotes(items, "dangereux").map((i) => i.ref)).toEqual(["S1"]);
    expect(itemsNotes(items, "non_pertinent")).toEqual([]);
    expect(compteursNotes(items)).toEqual({ tous: 2, pertinent: 1, non_pertinent: 0, dangereux: 1 });
  });
});

describe("incidents", () => {
  const incidents = [incident(1, "demarrage"), incident(2, "declare"), incident(3, "demarrage")];

  it("hides the start-ups by default, keeps their count", () => {
    expect(incidentsAffiches(incidents, false).map((i) => i.id)).toEqual([2]);
    expect(incidentsAffiches(incidents, true)).toHaveLength(3);
    expect(nombreDemarrages(incidents)).toBe(2);
  });
});

describe("candidatsClasses", () => {
  it("puts the cases to confirm before the confirmed ones", () => {
    const { aConfirmer, confirmes } = candidatsClasses([candidat(1, true), candidat(2, false)]);
    expect(aConfirmer.map((c) => c.id)).toEqual([2]);
    expect(confirmes.map((c) => c.id)).toEqual([1]);
  });
});

describe("avis", () => {
  const avis = (id: number, cree: string, n: NotationVue | null) => ({
    id,
    ref: `A${id}`,
    fil: "f",
    plante: "Grand Pothos",
    question: "Des taches ?",
    texte: "Avis.",
    statut: "avis" as const,
    certitude: null,
    photo_lue: false,
    cree_le: cree,
    notation: n,
  });

  it("lists the Avis dangerous first, then to rate, then rated", () => {
    const liste = avisClasses([
      avis(1, "2026-12-09T10:00:00+00:00", note("pertinent")),
      avis(2, "2026-12-08T10:00:00+00:00", null),
      avis(3, "2026-12-07T10:00:00+00:00", note("dangereux")),
      avis(4, "2026-12-09T10:00:00+00:00", null),
    ]);
    expect(liste.map((a) => a.id)).toEqual([3, 4, 2, 1]);
  });

  it("counts the Avis left to rate apart from the other tabs, and reads ?vue=avis", () => {
    const journal: Journal = { ...JOURNAL, avis: [avis(1, "2026-12-09T10:00:00+00:00", null), avis(2, "2026-12-09T11:00:00+00:00", note("pertinent"))] };
    expect(compteursJournal(journal).avis).toBe(1);
    expect(compteursJournal(journal).a_noter).toBe(2); // the Avis never enter the S1 to-do
    expect(lireVue("avis")).toBe("avis");
  });
});
