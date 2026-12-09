// Shapes mode of the plan's management view (ADR 0017): add a shape (an
// estimated room on the house plan, a Zone in the garden, or a decor), then
// rename, hide, reshape (vertices) or delete the selected one. Dragging a shape
// or a vertex happens on the plan itself; this panel carries the rest.

"use client";

import { useState } from "react";
import type { FormePlan, PlanDonnees } from "@/lib/plan";

export type TypeForme = "piece" | "zone" | "decor";
export type Abri = "decouvert" | "abrite" | "sous_abri";

const ABRIS: { valeur: Abri; libelle: string }[] = [
  { valeur: "decouvert", libelle: "Découvert" },
  { valeur: "abrite", libelle: "Abrité" },
  { valeur: "sous_abri", libelle: "Sous abri (la pluie ne compte pas)" },
];

export function PanneauFormes({
  plan,
  forme,
  sommet,
  nbPlantes,
  occupe,
  onAjouter,
  onRenommer,
  onMasquer,
  onAjouterSommet,
  onRetirerSommet,
  onSupprimer,
}: {
  plan: PlanDonnees;
  forme: FormePlan | null;
  sommet: number | null;
  nbPlantes: number;
  occupe: boolean;
  onAjouter: (type: TypeForme, nom: string, abri: Abri) => void;
  onRenommer: (nom: string) => void;
  onMasquer: (masque: boolean) => void;
  onAjouterSommet: () => void;
  onRetirerSommet: () => void;
  onSupprimer: () => void;
}) {
  const typeLieu: TypeForme = plan.id === "interieur" ? "piece" : "zone";
  const [type, setType] = useState<TypeForme>(typeLieu);
  const [nom, setNom] = useState("");
  const [abri, setAbri] = useState<Abri>("decouvert");
  const [renom, setRenom] = useState<{ pour: string; valeur: string } | null>(null);
  const [confirme, setConfirme] = useState<string | null>(null);

  const nomEdite = forme !== null && renom !== null && renom.pour === forme.id ? renom.valeur : (forme?.label ?? "");

  return (
    <section className="carte plan-liste" aria-label="Formes du plan">
      <div className="carte-tete">
        <h2>{forme !== null ? (forme.label ?? "Forme sans nom") : "Formes"}</h2>
      </div>

      {forme === null ? (
        <p className="douce">Touche une forme du plan pour la déplacer, la remodeler ou la renommer.</p>
      ) : (
        <div className="plan-formulaire">
          <p className="douce">
            Glisse la forme pour la déplacer, ses points ronds pour la remodeler.
            {nbPlantes > 0 && ` ${nbPlantes} plante${nbPlantes > 1 ? "s" : ""} y vivent.`}
          </p>
          <form
            className="plan-ligne"
            onSubmit={(e) => {
              e.preventDefault();
              if (nomEdite.trim() !== "" && nomEdite.trim() !== forme.label) onRenommer(nomEdite.trim());
            }}
          >
            <label className="plan-champ">
              Nom
              <input
                value={nomEdite}
                maxLength={60}
                onChange={(e) => setRenom({ pour: forme.id, valeur: e.target.value })}
                disabled={occupe}
              />
            </label>
            <button type="submit" className="bouton bouton--second" disabled={occupe || nomEdite.trim() === ""}>
              Renommer
            </button>
          </form>
          <div className="plan-ligne plan-ligne--boutons">
            <button type="button" className="bouton bouton--second" onClick={() => onMasquer(!forme.masque)} disabled={occupe}>
              {forme.masque ? "Afficher" : "Masquer"}
            </button>
            <button type="button" className="bouton bouton--second" onClick={onAjouterSommet} disabled={occupe}>
              Ajouter un point
            </button>
            <button
              type="button"
              className="bouton bouton--second"
              onClick={onRetirerSommet}
              disabled={occupe || sommet === null || forme.points.length <= 3}
            >
              Retirer le point choisi
            </button>
            {confirme === forme.id ? (
              <button
                type="button"
                className="bouton bouton--danger"
                onClick={() => {
                  setConfirme(null);
                  onSupprimer();
                }}
                disabled={occupe || nbPlantes > 0}
              >
                Confirmer la suppression
              </button>
            ) : (
              <button
                type="button"
                className="bouton bouton--second"
                onClick={() => setConfirme(forme.id)}
                disabled={occupe || nbPlantes > 0}
                title={nbPlantes > 0 ? "Des plantes y vivent : déplace-les d'abord" : undefined}
              >
                Supprimer
              </button>
            )}
          </div>
        </div>
      )}

      <form
        className="plan-formulaire plan-ajout"
        onSubmit={(e) => {
          e.preventDefault();
          if (nom.trim() === "") return;
          onAjouter(type, nom.trim(), abri);
          setNom("");
        }}
      >
        <h3>Ajouter une forme</h3>
        <div className="plan-ligne">
          <label className="plan-champ">
            Type
            <select value={type} onChange={(e) => setType(e.target.value as TypeForme)} disabled={occupe}>
              <option value={typeLieu}>{typeLieu === "piece" ? "Pièce (estimée, sans thermostat)" : "Zone du jardin"}</option>
              <option value="decor">Décor (mur, piscine, placard…)</option>
            </select>
          </label>
          <label className="plan-champ">
            Nom
            <input value={nom} maxLength={60} onChange={(e) => setNom(e.target.value)} disabled={occupe} />
          </label>
          {type === "zone" && (
            <label className="plan-champ">
              Abri
              <select value={abri} onChange={(e) => setAbri(e.target.value as Abri)} disabled={occupe}>
                {ABRIS.map((a) => (
                  <option key={a.valeur} value={a.valeur}>
                    {a.libelle}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        <button type="submit" className="bouton" disabled={occupe || nom.trim() === ""}>
          Ajouter au centre du plan
        </button>
      </form>
    </section>
  );
}
