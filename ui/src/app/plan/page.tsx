// Plan (ADR 0017): the house and the garden as two plans. Tap a room or zone
// to see its plants; the plants without a position wait in the « à placer »
// tray. « Modifier le plan » opens the management view: pick a plant in the
// tray then tap the plan to drop it, drag a placed pastille to move it, or
// take it off the plan. Dropping into another room or Zone changes the
// plant's room or Zone (the server decides, from the shape under the point).
// The « Formes » tool draws, reshapes, renames, hides and deletes the shapes
// (a drawn room or Zone becomes a real one on the server).

"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { apiDelete, apiPost, apiPut } from "@/lib/api";
import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Onglets, idPanneau } from "@/components/Onglets";
import { PanneauFormes, type Abri, type TypeForme } from "@/components/PanneauFormes";
import { PlanVue } from "@/components/PlanVue";
import { useEcran } from "@/lib/hooks";
import { etatPlante } from "@/lib/etat";
import {
  aPlacer,
  ajouterSommet,
  lienFiche,
  planDePlante,
  plantesDeForme,
  rectangleParDefaut,
  retirerSommet,
  type Point,
  type Points,
  type PlanDonnees,
  type PlansReponse,
} from "@/lib/plan";
import type { Inventaire, Plante } from "@/lib/types";

function LignePlante({
  plante,
  lieu,
  plan,
  edition,
  choisie,
  onChoisir,
  onRetirer,
}: {
  plante: Plante;
  lieu: string;
  plan: PlanDonnees["id"];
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
      <Link href={lienFiche(plante, plan)} className="plan-plante">
        <span className="plan-plante-point" style={{ background: etat.feuille }} aria-hidden="true" />
        <span className="plan-plante-nom">{plante.nom}</span>
        <span className="douce">{lieu}</span>
        <span className="plan-plante-etat">{etat.libelle}</span>
      </Link>
    </li>
  );
}

function PlanInterne() {
  const plans = useEcran<PlansReponse>("/plans");
  const inventaire = useEcran<Inventaire>("/inventory");
  // Back from a fiche: `?plan=exterieur` reopens the right tab.
  const voulu = useSearchParams().get("plan");
  const [actif, setActif] = useState<"interieur" | "exterieur">(voulu === "exterieur" ? "exterieur" : "interieur");
  const [selection, setSelection] = useState<string | null>(null);
  const [edition, setEdition] = useState(false);
  const [aPoser, setAPoser] = useState<string | null>(null);
  const [probleme, setProbleme] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);
  const [outil, setOutil] = useState<"plantes" | "formes">("plantes");
  const [sommet, setSommet] = useState<number | null>(null);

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

  async function enregistrer<T>(action: () => Promise<T>): Promise<T | undefined> {
    setOccupe(true);
    setProbleme(null);
    try {
      const resultat = await action();
      // A drawn room or Zone is a real one now: both screens' data change.
      inventaire.recharger();
      plans.recharger();
      setAPoser(null);
      return resultat;
    } catch (e) {
      setProbleme(e instanceof Error ? e.message : "Erreur inconnue");
      return undefined;
    } finally {
      setOccupe(false);
    }
  }

  const chemin = (id: string) => `/plans/${plan?.id}/formes/${encodeURIComponent(id)}`;
  const changer = (id: string, corps: Record<string, unknown>) => enregistrer(() => apiPut(chemin(id), corps));
  async function ajouterForme(type: TypeForme, nom: string, abri: Abri) {
    if (plan === null) return;
    const cree = await enregistrer(() =>
      apiPost<{ id: string }>(`/plans/${plan.id}/formes`, {
        type,
        label: nom,
        points: rectangleParDefaut(plan),
        abri,
      }),
    );
    if (cree !== undefined) {
      setSelection(cree.id);
      setSommet(null);
    }
  }
  async function pointsChanges(id: string, points: Points) {
    setSommet(null);
    await changer(id, { points });
  }

  const poser = (id: string, position: Point) =>
    enregistrer(() => apiPut(`/inventory/plants/${encodeURIComponent(id)}/position`, { plan: plan?.id, ...position }));
  const retirer = (id: string) =>
    enregistrer(() => apiDelete(`/inventory/plants/${encodeURIComponent(id)}/position`));

  function basculerEdition() {
    setEdition((v) => !v);
    setAPoser(null);
    setSommet(null);
    setProbleme(null);
    setOutil("plantes");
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
              edition={edition && outil === "plantes" && !occupe}
              modeFormes={edition && outil === "formes" && !occupe}
              sommet={sommet}
              onSommet={setSommet}
              onFormeChangee={(id, points) => void pointsChanges(id, points)}
              aPoser={aPoser}
              onPoser={(position) => aPoser !== null && void poser(aPoser, position)}
              onDeplacer={(id, position) => void poser(id, position)}
              lieu={lieu}
            />
            {probleme !== null && (
              <p className="plan-probleme" role="alert">
                {probleme}
              </p>
            )}
            {edition && (
              <div className="plan-outils-mode" role="group" aria-label="Outil">
                <button type="button" className="puce" aria-pressed={outil === "plantes"} onClick={() => setOutil("plantes")}>
                  Plantes
                </button>
                <button type="button" className="puce" aria-pressed={outil === "formes"} onClick={() => setOutil("formes")}>
                  Formes
                </button>
              </div>
            )}
            {edition && outil === "plantes" && (
              <p className="douce plan-aide">
                {aPoser !== null
                  ? "Touche le plan pour poser la plante. Touche-la de nouveau dans la liste pour annuler."
                  : "Choisis une plante dans la liste, puis touche le plan. Glisse une pastille pour la déplacer."}
              </p>
            )}

            {edition && outil === "formes" ? (
              <PanneauFormes
                key={plan.id}
                plan={plan}
                forme={forme}
                sommet={sommet}
                nbPlantes={forme === null ? 0 : plantesDeForme(forme, plantes).length}
                occupe={occupe}
                onAjouter={(type, nom, abri) => void ajouterForme(type, nom, abri)}
                onRenommer={(nom) => forme !== null && void changer(forme.id, { label: nom })}
                onMasquer={(masque) => forme !== null && void changer(forme.id, { masque })}
                onAjouterSommet={() => forme !== null && void pointsChanges(forme.id, ajouterSommet(forme.points))}
                onRetirerSommet={() =>
                  forme !== null && sommet !== null && void pointsChanges(forme.id, retirerSommet(forme.points, sommet))
                }
                onSupprimer={() => {
                  if (forme === null) return;
                  setSelection(null);
                  void enregistrer(() => apiDelete(chemin(forme.id)));
                }}
              />
            ) : (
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
                      plan={plan.id}
                      edition={edition}
                      choisie={aPoser === p.id}
                      onChoisir={() => setAPoser(aPoser === p.id ? null : p.id)}
                      onRetirer={() => void retirer(p.id)}
                    />
                  ))}
                </ul>
              )}
            </section>
            )}
          </div>
        </>
      )}
    </Cadre>
  );
}

export default function PlanPage() {
  // useSearchParams needs a Suspense boundary under static export.
  return (
    <Suspense fallback={<FeuilleAttente chargement />}>
      <PlanInterne />
    </Suspense>
  );
}
