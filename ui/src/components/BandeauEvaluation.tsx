// The Période d'évaluation at a glance (ADR 0010): day count, end date and
// the four success criteria of the PoC, read from GET /evaluation. Read only.
// After the end, 7 days of catch-up to rate the last items (ADR 0011).

import { dateCourte, nombreFr } from "@/lib/format";
import { criteres } from "@/lib/evaluation";
import type { Evaluation } from "@/lib/types";

export function BandeauEvaluation({ evaluation }: { evaluation: Evaluation }) {
  if (evaluation.statut === "non_demarree") {
    return (
      <section className="bandeau-evaluation" aria-label="Période d'évaluation">
        <p className="douce">Période d&apos;évaluation non démarrée : la date de départ n&apos;est pas configurée.</p>
      </section>
    );
  }
  const extension = evaluation.continuite.extension_heures;
  return (
    <section className="bandeau-evaluation" aria-label="Période d'évaluation">
      <p className="bandeau-evaluation-tete">
        <strong>
          {evaluation.statut === "terminee"
            ? "Période terminée"
            : evaluation.statut === "rattrapage"
              ? `Rattrapage jusqu'au ${dateCourte(evaluation.fin_rattrapage)}`
              : `Jour ${evaluation.jour}`}
        </strong>{" "}
        · du {dateCourte(evaluation.debut)} au {dateCourte(evaluation.fin)}
        {extension > 0 && ` (prolongée de ${nombreFr(extension)} h d'interruption)`}
      </p>
      <ul className="criteres">
        {criteres(evaluation).map((c) => (
          <li className={`critere critere--${c.etat}`} key={c.code}>
            <span className="critere-code">{c.code}</span>
            <span className="critere-valeur">{c.valeur}</span>
            <span className="critere-libelle">{c.libelle}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
