// The E7 list order and words (ADR 0010).

import { describe, expect, it } from "vitest";
import { itemsJournal, motFamille, motIncident, motNote, rubrique } from "./journal";
import type { Journal, NotationVue } from "./types";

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
  candidats: [],
  incidents: [],
  stats: { notees: 2, pertinents: 1, dangereux: 1, part_pertinents: 0.5, a_noter: 2, proactives_ce_mois: 3 },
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
