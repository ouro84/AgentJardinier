// Plan (ADR 0017): the house and the garden as two plans. Read-only for now:
// tap a room or zone to see its plants; the plants without a position wait in
// the « à placer » tray (placing them comes with the next PR).

"use client";

import { useState } from "react";
import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Onglets, idPanneau } from "@/components/Onglets";
import { PlanVue } from "@/components/PlanVue";
import { useEcran } from "@/lib/hooks";
import { etatPlante } from "@/lib/etat";
import { aPlacer, planDePlante, plantesDeForme, type PlansReponse } from "@/lib/plan";
import type { Inventaire, Plante } from "@/lib/types";

function LignePlante({ plante, lieu }: { plante: Plante; lieu: string }) {
  const etat = etatPlante(plante);
  return (
    <li>
      <Link href={`/plante?id=${encodeURIComponent(plante.id)}`} className="plan-plante">
        <span className="plan-plante-point" style={{ background: etat.feuille }} aria-hidden="true" />
        <span className="plan-plante-nom">{plante.nom}</span>
        <span className="douce">{lieu}</span>
        <span className="plan-plante-etat">{etat.libelle}</span>
      </Link>
    </li>
  );
}

export default function PlanPage() {
  const plans = useEcran<PlansReponse>("/plans");
  const inventaire = useEcran<Inventaire>("/inventory");
  const [actif, setActif] = useState<"interieur" | "exterieur">("interieur");
  const [selection, setSelection] = useState<string | null>(null);

  const erreur = plans.erreur ?? inventaire.erreur;
  const donneesPlans = plans.donnees?.plans ?? [];
  const inv = inventaire.donnees;
  const plan = donneesPlans.find((p) => p.id === actif) ?? donneesPlans[0] ?? null;

  const libellesPieces = new Map((inv?.pieces ?? []).map((p) => [p.entity_id, p.label]));
  const plantes = inv?.plants ?? [];
  const forme = plan?.formes.find((f) => f.id === selection) ?? null;

  function lieu(plante: Plante): string {
    const zone = plan?.formes.find((f) => f.type === "zone" && f.ref === plante.zone)?.label;
    return zone ?? libellesPieces.get(plante.piece) ?? plante.piece;
  }

  const liste = plan === null ? [] : forme !== null ? plantesDeForme(forme, plantes) : aPlacer(plan, plantes);

  return (
    <Cadre titre="Plan" sousTitre="La maison et le jardin · lecture seule">
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {erreur === null && (plans.donnees === null || inv === null) && <FeuilleAttente chargement />}

      {erreur === null && plans.donnees !== null && inv !== null && plan === null && (
        <p className="douce">Aucun plan n&apos;est déclaré (config/plans.yaml).</p>
      )}

      {plan !== null && inv !== null && (
        <>
          <Onglets
            libelle="Plans"
            actif={plan.id}
            onglets={donneesPlans.map((p) => ({
              id: p.id,
              libelle: p.label,
              compte: plantes.filter((x) => planDePlante(x) === p.id).length,
            }))}
            onChoisir={(id) => {
              setActif(id);
              setSelection(null);
            }}
          />
          <div role="tabpanel" id={idPanneau(plan.id)} aria-labelledby={`onglet-${plan.id}`}>
            <PlanVue key={plan.id} plan={plan} plantes={plantes} selection={selection} onChoisir={setSelection} />

            <section className="carte plan-liste" aria-live="polite">
              <div className="carte-tete">
                <h2>
                  {forme !== null ? `Dans ${forme.label ?? ""}` : "À placer"}
                  <span className="meta"> · {liste.length}</span>
                </h2>
                {forme !== null && (
                  <button type="button" className="lien-discret" onClick={() => setSelection(null)}>
                    Voir les plantes à placer
                  </button>
                )}
              </div>
              {liste.length === 0 ? (
                <p className="douce">
                  {forme !== null ? "Aucune plante ici." : "Toutes les plantes de ce plan sont placées."}
                </p>
              ) : (
                <ul className="plan-plantes">
                  {liste.map((p) => (
                    <LignePlante key={p.id} plante={p} lieu={lieu(p)} />
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      )}
    </Cadre>
  );
}
