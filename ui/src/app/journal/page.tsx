// E7 - Journal de pertinence (Stitch "Sollicitations poussées sur Hermes"):
// every Sollicitation (the agent's voice) is rated in one tap. The ratings
// table is append-only; the refetch brings the truth and the S1 counts back
// from the server.

"use client";

import { Cadre } from "@/components/Cadre";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Notation } from "@/components/Notation";
import { useEcran } from "@/lib/hooks";
import { dateCourte, heureCourte, nombreFr } from "@/lib/format";
import { motSollicitation } from "@/lib/mots";
import type { Journal } from "@/lib/types";

const TEINTES: Record<string, string> = {
  alerte_etat: "ambre",
  retard: "retard",
  consigne_meteo: "bleu",
  guidance: "terre",
  recap: "ok",
};

export default function JournalPage() {
  const { donnees, erreur, chargement, recharger } = useEcran<Journal>("/solicitations");
  const stats = donnees?.stats ?? null;

  return (
    <Cadre
      titre="Journal de pertinence"
      sousTitre={
        stats === null
          ? "Lecture du journal…"
          : `${stats.notees} notée${stats.notees > 1 ? "s" : ""} · ${stats.proactives_ce_mois} poussée${stats.proactives_ce_mois > 1 ? "s" : ""} ce mois`
      }
      actions={
        stats !== null && stats.part_pertinents !== null ? (
          <span className="etat-cycle">
            <span>
              Pertinent : <b className="taux">{nombreFr(stats.part_pertinents * 100)} %</b>
            </span>
            <span>objectif ≥ 90 %</span>
          </span>
        ) : undefined
      }
    >
      <FeuilleAttente chargement={chargement} erreur={erreur} />
      {donnees !== null &&
        (donnees.sollicitations.length === 0 ? (
          <FeuilleAttente vide="Aucune Sollicitation poussée sur Hermes pour l'instant." />
        ) : (
          <div className="grille-sollicitations">
            {donnees.sollicitations.map((s) => (
              <article className="sollicitation" key={s.id}>
                <div className="sollicitation-tete">
                  <span className={`pastille pastille--nu pastille--${TEINTES[s.type] ?? "neutre"}`}>
                    {motSollicitation(s.type)}
                    {s.plante !== null && ` · ${s.plante}`}
                  </span>
                  <span>
                    {dateCourte(s.envoyee_le)} · {heureCourte(s.envoyee_le)}
                  </span>
                </div>
                <p>« {s.texte} »</p>
                <Notation sollicitation={s} onNote={recharger} libelle="Votre note :" />
              </article>
            ))}
          </div>
        ))}
    </Cadre>
  );
}
