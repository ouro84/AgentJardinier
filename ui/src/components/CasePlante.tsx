// La case de planche : l'aplat de fond EST l'État, la miniature au trait
// recolorée, le dernier Conseil en phylactère (la voix de l'agent).
// Sur la liste E2, le phylactère ne paraît que sur la première case hors
// zone (le contrat de composition) ; les autres Conseils vivent en fiche.

"use client";

import { useRouter } from "next/navigation";
import { Miniature } from "./Miniature";
import { ilYAgoPourDeclaration } from "@/lib/format";
import type { Plante } from "@/lib/types";

const PRIORITE_FOND = ["air_sec", "air_humide", "froid", "chaud"];

export function CasePlante({
  plante,
  phylactere = false,
}: {
  plante: Plante;
  phylactere?: boolean;
}) {
  const router = useRouter();
  const fond = PRIORITE_FOND.find((id) => plante.etats.ids.includes(id)) ?? "ok";
  const arrose = ilYAgoPourDeclaration(plante.declarations["arrosage"]?.date ?? null);
  const etatMots =
    plante.etats.ids.length === 0
      ? "Ok"
      : plante.etats.labels
          .map((mot, i) => (i === 0 ? mot.charAt(0).toUpperCase() + mot.slice(1) : mot))
          .join(" · ");

  return (
    <button
      type="button"
      className={`case case--${fond}`}
      onClick={() => {
        router.push(`/plante?id=${encodeURIComponent(plante.id)}`);
      }}
    >
      <Miniature espece={plante.espece} />
      <span className="texte">
        <h2>{plante.nom}</h2>
        <p className="latin">{plante.espece}</p>
        <p className="etat">
          <span className="point" />
          {etatMots}
          {arrose !== null && <span> · arrosé {arrose}</span>}
          {plante.retards.map((retard) => (
            <span key={retard.type} className="badge badge--retard">
              Retard {retard.type} · {retard.jours} j
            </span>
          ))}
        </p>
        {phylactere && plante.conseil !== null && (
          <span className="phylactere">{plante.conseil.texte}</span>
        )}
      </span>
    </button>
  );
}
