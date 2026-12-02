// The four PoC criteria as the Journal banner says them (PRD § 3, ADR 0010).
// "atteint" is green, "manque" red; "en_cours" while the verdict is open.

import { nombreFr } from "./format";
import type { EvaluationEnCours } from "./types";

export type EtatCritere = "atteint" | "manque" | "en_cours";

export interface Critere {
  code: "S1" | "S2" | "S3" | "S4";
  valeur: string;
  libelle: string;
  etat: EtatCritere;
}

function pourcent(part: number | null): string {
  return part === null ? "—" : `${nombreFr(part * 100)} %`;
}

export function criteres(e: EvaluationEnCours): Critere[] {
  const finie = e.statut === "terminee";
  const s1 = e.s1;
  const moisFinis = e.s3.mois.filter((m) => m.termine);
  const s3Manque = moisFinis.some((m) => m.valeur < 1);
  const courant = e.s3.mois.find((m) => !m.termine) ?? e.s3.mois[e.s3.mois.length - 1];
  return [
    {
      code: "S1",
      valeur: pourcent(s1.part),
      libelle: s1.valide
        ? `pertinentes (objectif ≥ 90 %) · couverture ${pourcent(s1.couverture)}`
        : `pertinentes · couverture ${pourcent(s1.couverture)}, il faut 80 % · ${s1.a_noter} à noter`,
      etat: s1.atteint ? "atteint" : finie ? "manque" : "en_cours",
    },
    {
      code: "S2",
      valeur: String(e.s2.valeur),
      libelle: e.s2.valeur === 1 ? "Conseil dangereux (objectif 0)" : "Conseils dangereux (objectif 0)",
      etat: e.s2.atteint ? "atteint" : "manque",
    },
    {
      code: "S3",
      valeur: String(courant?.valeur ?? 0),
      libelle: `proactifs actionnables ce mois (objectif ≥ 1 par mois)`,
      etat: s3Manque ? "manque" : finie ? "atteint" : "en_cours",
    },
    {
      code: "S4",
      valeur: String(e.s4.valeur),
      libelle: `cas multi-facteur confirmé${e.s4.valeur > 1 ? "s" : ""} · ${e.s4.candidats} candidat${e.s4.candidats > 1 ? "s" : ""}`,
      etat: e.s4.atteint ? "atteint" : finie ? "manque" : "en_cours",
    },
  ];
}
