// La plaque du folio : échelle fixe (44×44), l'État porté par la feuille
// recolorée et le mot d'état, le dernier geste d'Arnaud en tampon daté
// compact, la voix de l'agent en annotation graphite. Sur la liste E2,
// l'annotation ne paraît que sur la première plaque hors zone (le contrat
// de composition) ; les autres Conseils vivent en fiche. La cible est un
// lien étiré : le titre reste un titre (aucun titre dans un bouton).

"use client";

import Link from "next/link";
import { Miniature } from "./Miniature";
import { dateFrancaise, ilYAgoPourDeclaration } from "@/lib/format";
import { classeTampon } from "@/lib/mots";
import type { Plante } from "@/lib/types";

const PRIORITE_ETAT = ["air_sec", "air_humide", "froid", "chaud"];

export function PlaquePlante({
  plante,
  annotation = false,
}: {
  plante: Plante;
  annotation?: boolean;
}) {
  const etat = PRIORITE_ETAT.find((id) => plante.etats.ids.includes(id));
  const retard = plante.retards.length > 0;
  const fond = retard ? "retard" : etat !== undefined ? "hors" : "ok";
  const motEtat =
    plante.etats.ids.length === 0
      ? "Ok"
      : plante.etats.labels
          .map((mot, i) => (i === 0 ? mot.charAt(0).toUpperCase() + mot.slice(1) : mot))
          .join(" · ");
  const arrose = plante.declarations["arrosage"];
  const ilYaArrose = ilYAgoPourDeclaration(arrose?.date ?? null);

  return (
    <div className={`plaque plaque--${fond}${etat !== undefined ? ` plaque--${etat}` : ""}`}>
      <Miniature espece={plante.espece} />
      <span className="texte">
        <h2>{plante.nom}</h2>
        <p className="espece">{plante.espece}</p>
        <p className="etat-ligne">
          <span className="point" />
          {ilYaArrose !== null && <span>arrosé {ilYaArrose}</span>}
          {plante.retards.map((r) => (
            <span key={r.type} className="badge badge--retard">
              Retard {r.type} · {r.jours} j
            </span>
          ))}
        </p>
        {annotation && plante.conseil !== null && (
          <span className="annotation">
            <b>Annotation de l&apos;agent</b>
            {plante.conseil.texte}
          </span>
        )}
      </span>
      <span className="colonne-etat">
        <span className={`mot-etat${retard ? " mot-etat--retard" : etat !== undefined ? " mot-etat--hors" : ""}`}>
          {motEtat}
        </span>
        {arrose !== null && (
          <span className={`tampon ${classeTampon("arrosage")}`}>
            Arrosé · {dateFrancaise(arrose.date)}
          </span>
        )}
      </span>
      <Link
        href={`/plante?id=${encodeURIComponent(plante.id)}`}
        className="plaque-lien"
        aria-label={`Fiche de ${plante.nom}`}
      />
    </div>
  );
}
