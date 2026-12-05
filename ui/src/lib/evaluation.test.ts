// The Journal banner words and states (ADR 0010).

import { describe, expect, it } from "vitest";
import { criteres } from "./evaluation";
import type { EvaluationEnCours } from "./types";

function evaluation(surcharge: Partial<EvaluationEnCours> = {}): EvaluationEnCours {
  return {
    statut: "en_cours",
    debut: "2026-12-07T00:00:00+00:00",
    fin: "2027-03-07T00:00:00+00:00",
    fin_rattrapage: "2027-03-14T00:00:00+00:00",
    jour: 40,
    continuite: { interruptions: [], extension_heures: 0 },
    s1: { servis: 20, notees: 18, pertinents: 17, a_noter: 2, part: 17 / 18, couverture: 0.9, seuil: 0.9, couverture_min: 0.8, valide: true, atteint: true },
    s2: { valeur: 0, seuil: 0, atteint: true, dossiers: [] },
    s3: {
      mois: [
        { debut: "2026-12-07", fin: "2027-01-07", valeur: 2, termine: true },
        { debut: "2027-01-07", fin: "2027-02-07", valeur: 0, termine: false },
        { debut: "2027-02-07", fin: "2027-03-07", valeur: 0, termine: false },
      ],
      seuil: 1,
      atteint: false,
    },
    s4: { candidats: 3, valeur: 0, seuil: 1, atteint: false, cas: [] },
    incidents: { total: 0, par_type: {}, declares: 0 },
    couts: { appels: 0, par_usage: {}, servis: 0, servis_par_repli: 0, epuises: 0, part_repli: null, tokens_par_maillon: {} },
    ...surcharge,
  };
}

describe("criteres", () => {
  it("reads a running period", () => {
    const [s1, s2, s3, s4] = criteres(evaluation());
    expect(s1.etat).toBe("atteint");
    expect(s2.etat).toBe("atteint");
    expect(s3).toMatchObject({ valeur: "0", etat: "en_cours" }); // current month still open
    expect(s4).toMatchObject({ valeur: "0", etat: "en_cours", libelle: "cas multi-facteur confirmé · 3 candidats" });
  });

  it("asks for ratings while the coverage is too low", () => {
    const [s1] = criteres(
      evaluation({ s1: { servis: 10, notees: 5, pertinents: 5, a_noter: 5, part: 1, couverture: 0.5, seuil: 0.9, couverture_min: 0.8, valide: false, atteint: false } }),
    );
    expect(s1.etat).toBe("en_cours");
    expect(s1.libelle).toContain("il faut 80 %");
    expect(s1.libelle).toContain("5 à noter");
  });

  it("flags a dangerous Conseil and a month without proactive Conseil", () => {
    const e = evaluation({ s2: { valeur: 1, seuil: 0, atteint: false, dossiers: [] } });
    e.s3.mois[1] = { ...e.s3.mois[1], termine: true };
    const [, s2, s3] = criteres(e);
    expect(s2).toMatchObject({ etat: "manque", libelle: "Conseil dangereux (objectif 0)" });
    expect(s3.etat).toBe("manque");
  });
});
