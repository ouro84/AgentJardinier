// Plan (ADR 0017): the house and the garden as two plans. Tap a room or zone
// to see its plants; the plants without a position wait in the « à placer »
// tray. « Modifier le plan » opens the management view: pick a plant in the
// tray then tap the plan to drop it, drag a placed pastille to move it, or
// take it off the plan. Dropping into another room or Zone changes the
// plant's room or Zone (the server decides, from the shape under the point).

"use client";

import { useState } from "react";
import { apiDelete, apiPut } from "@/lib/api";
import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Onglets, idPanneau } from "@/components/Onglets";
import { PlanVue } from "@/components/PlanVue";
import { useEcran } from "@/lib/hooks";
import { etatPlante } from "@/lib/etat";
import { aPlacer, planDePlante, plantesDeForme, type Point, type PlansReponse } from "@/lib/plan";
import type { Inventaire, Plante } from "@/lib/types";

function LignePlante({
  plante,
  lieu,
  edition,
  choisie,
  onChoisir,
  onRetirer,
}: {
  plante: Plante;
  lieu: string;
  edition: boolean;
  choisie: boolean;
  onChoisir: () => void;
  onRetirer: () => void;
}) {
  const etat = etatPlante(plante);
  if (edition) {
    const placee = plante.position != null;
    return (
      <li className="plan-plante-edition">
        <button
          type="button"
          className="plan-plante"
          aria-pressed={choisie}
          onClick={onChoisir}
          disabled={placee}
        >
          <span className="plan-plante-point" style={{ background: etat.feuille }} aria-hidden="true" />
          <span className="plan-plante-nom">{plante.nom}</span>
          <span className="douce">{lieu}</span>
          <span className="plan-plante-etat">{placee ? "Placée" : choisie ? "Touche le plan" : "À placer"}</span>
        </button>
        {placee && (
          <button type="button" className="lien-discret" onClick={onRetirer}>
            Retirer du plan
          </button>
        )}
      </li>
    );
  }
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
  const [edition, setEdition] = useState(false);
  const [aPoser, setAPoser] = useState<string | null>(null);
  const [probleme, setProbleme] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);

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

  async function enregistrer(action: () => Promise<unknown>) {
    setOccupe(true);
    setProbleme(null);
    try {
      await action();
      inventaire.recharger();
      setAPoser(null);
    } catch (e) {
      setProbleme(e instanceof Error ? e.message : "Erreur inconnue");
    } finally {
      setOccupe(false);
    }
  }

  const poser = (id: string, position: Point) =>
    enregistrer(() => apiPut(`/inventory/plants/${encodeURIComponent(id)}/position`, { plan: plan?.id, ...position }));
  const retirer = (id: string) =>
    enregistrer(() => apiDelete(`/inventory/plants/${encodeURIComponent(id)}/position`));

  function basculerEdition() {
    setEdition((v) => !v);
    setAPoser(null);
    setProbleme(null);
  }

  const liste = plan === null ? [] : forme !== null ? plantesDeForme(forme, plantes) : aPlacer(plan, plantes);

  return (
    <Cadre
      titre="Plan"
      sousTitre={edition ? "Mode modification : place et déplace les plantes" : "La maison et le jardin"}
      actions={
        plan !== null ? (
          <button type="button" className={`bouton${edition ? "" : " bouton--second"}`} onClick={basculerEdition}>
            {edition ? "Terminer" : "Modifier le plan"}
          </button>
        ) : undefined
      }
    >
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
              setAPoser(null);
            }}
          />
          <div role="tabpanel" id={idPanneau(plan.id)} aria-labelledby={`onglet-${plan.id}`}>
            <PlanVue
              key={plan.id}
              plan={plan}
              plantes={plantes}
              selection={selection}
              onChoisir={setSelection}
              edition={edition && !occupe}
              aPoser={aPoser}
              onPoser={(position) => aPoser !== null && void poser(aPoser, position)}
              onDeplacer={(id, position) => void poser(id, position)}
            />
            {probleme !== null && (
              <p className="plan-probleme" role="alert">
                {probleme}
              </p>
            )}
            {edition && (
              <p className="douce plan-aide">
                {aPoser !== null
                  ? "Touche le plan pour poser la plante. Touche-la de nouveau dans la liste pour annuler."
                  : "Choisis une plante dans la liste, puis touche le plan. Glisse une pastille pour la déplacer."}
              </p>
            )}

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
                    <LignePlante
                      key={p.id}
                      plante={p}
                      lieu={lieu(p)}
                      edition={edition}
                      choisie={aPoser === p.id}
                      onChoisir={() => setAPoser(aPoser === p.id ? null : p.id)}
                      onRetirer={() => void retirer(p.id)}
                    />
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
