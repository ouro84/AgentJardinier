// Mini fiche shown under the plan when a pastille is tapped (ADR 0017): the
// plant's photo, name, species and État, and a way to the full fiche. A group
// that cannot split any further (same spot) lists its plants instead.

"use client";

import Link from "next/link";
import { Illustration } from "./Miniature";
import { etatPlante } from "@/lib/etat";
import { lienFiche, type PlanDonnees } from "@/lib/plan";
import type { Plante } from "@/lib/types";

export function MiniFichePlan({
  plantes,
  plan,
  lieu,
  onFermer,
}: {
  plantes: Plante[];
  plan: PlanDonnees["id"];
  lieu: (plante: Plante) => string;
  onFermer: () => void;
}) {
  return (
    <section className="plan-mini" aria-label={plantes.length === 1 ? `Plante : ${plantes[0].nom}` : "Plantes au même endroit"}>
      <ul>
        {plantes.map((p) => {
          const etat = etatPlante(p);
          return (
            <li key={p.id}>
              <Illustration espece={p.espece} feuille={etat.feuille} illustration={p.illustration} />
              <div className="plan-mini-texte">
                <strong>{p.nom}</strong>
                <span className="espece">{p.espece}</span>
                <span className="meta">
                  {lieu(p)} · <span className={`pastille pastille--${etat.teinte}`}>{etat.libelle}</span>
                </span>
              </div>
              <Link href={lienFiche(p, plan)} className="bouton bouton--second">
                Ouvrir la fiche
              </Link>
            </li>
          );
        })}
      </ul>
      <button type="button" className="lien-discret" onClick={onFermer}>
        Fermer
      </button>
    </section>
  );
}
