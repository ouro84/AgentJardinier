// E2 - Inventaire (liste) : le point d'entrée du folio. Ligne de tête
// mono, titre + compteur, « + », chips filtre, plaques à échelle fixe
// une par plante (la feuille recolorée EST l'État, l'annotation graphite
// porte la voix de l'agent). Desktop ≥1024px : deux colonnes de plaques
// + observatoire en vis-à-vis (nav masquée).

"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { PlaquePlante } from "@/components/PlaquePlante";
import { Onglets } from "@/components/Onglets";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { BouclePanel } from "@/components/BouclePanel";
import { useEcran } from "@/lib/hooks";
import { nombreFr, saisonCourte } from "@/lib/format";
import type { Activite, Inventaire } from "@/lib/types";

type Filtre = "toutes" | "horszone";

export default function InventairePage() {
  const { donnees, erreur, chargement } = useEcran<Inventaire>("/inventory");
  const [filtre, setFiltre] = useState<Filtre>("toutes");

  const plantesFiltrees = useMemo(() => {
    if (donnees === null) return [];
    if (filtre === "horszone") return donnees.plants.filter((p) => p.etats.ids.length > 0);
    return donnees.plants;
  }, [donnees, filtre]);

  // La première plaque hors zone porte l'annotation (voix de l'agent) ;
  // à défaut de plante hors zone, la première plaque du folio.
  const indexPremiereHorsZone = useMemo(() => {
    const dansFiltre = plantesFiltrees.findIndex((p) => p.etats.ids.length > 0);
    return dansFiltre === -1 ? 0 : dansFiltre;
  }, [plantesFiltrees]);

  if (erreur !== null) {
    return (
      <main className="folio">
        <EnteteInventaire donnees={null} />
        <FeuilleAttente erreur={erreur} />
        <Onglets />
      </main>
    );
  }

  return (
    <main className="folio folio-accueil feuille-entre">
      <div className="colonne-inventaire">
        <EnteteInventaire donnees={donnees} />
        {donnees !== null && (
          <>
            <div className="filtres" aria-label="Filtres d'inventaire">
              <button
                type="button"
                className="puce"
                aria-pressed={filtre === "toutes"}
                onClick={() => setFiltre("toutes")}
              >
                Toutes ({donnees.compteurs.plantes})
              </button>
              <button
                type="button"
                className="puce puce--horszone"
                aria-pressed={filtre === "horszone"}
                onClick={() => setFiltre("horszone")}
              >
                Hors zone ({donnees.compteurs.hors_zone})
              </button>
            </div>
            <div className="liste">
              {plantesFiltrees.map((plante, index) => (
                <PlaquePlante
                  plante={plante}
                  // Le contrat de composition : une annotation, sur la
                  // première plaque hors zone du folio.
                  annotation={index === indexPremiereHorsZone}
                  key={plante.id}
                />
              ))}
              {plantesFiltrees.length === 0 && (
                <FeuilleAttente vide="Aucune plante dans ce filtre." />
              )}
            </div>
          </>
        )}
        {donnees === null && <FeuilleAttente chargement={chargement} />}
        <Onglets />
      </div>

      {/* Observatoire vis-à-vis : ne s'affiche qu'à ≥1024px (CSS). */}
      <aside className="panneau" aria-label="Observatoire Boucle">
        <BouclePanneauCharge inventaire={donnees} />
      </aside>
    </main>
  );
}

function EnteteInventaire({ donnees }: { donnees: Inventaire | null }) {
  const piecePrincipale =
    donnees?.pieces.find((p) => p.measured) ?? donnees?.pieces[0] ?? null;
  return (
    <>
      <p className="tete-mono">
        <span>AgentJardinier · Folio</span>
        <span>{saisonCourte()}</span>
      </p>
      <header className="entete">
        <div>
          <h1>Inventaire</h1>
          <p className="compteur">
            {donnees === null
              ? "…"
              : `${donnees.compteurs.plantes} plantes · ${donnees.compteurs.hors_zone} hors zone` +
                (piecePrincipale !== null && piecePrincipale.measures.humidity !== null
                  ? ` · ${piecePrincipale.label} ${nombreFr(piecePrincipale.measures.humidity)} %`
                  : "") +
                (piecePrincipale !== null && piecePrincipale.measures.temperature !== null
                  ? ` · ${nombreFr(piecePrincipale.measures.temperature)} °C`
                  : "")}
          </p>
          {donnees !== null && donnees.meteo.type !== null && (
            <p className="compteur" style={{ marginTop: 5 }}>
              <span className={`badge badge--${donnees.meteo.type}`}>
                {donnees.meteo.type === "gel" ? "Gel" : "Canicule"}
              </span>
            </p>
          )}
        </div>
        <Link href="/nouvelle" className="bouton-plus" aria-label="Ajouter une plante" style={{ marginLeft: "auto" }}>
          +
        </Link>
      </header>
    </>
  );
}

function BouclePanneauCharge({ inventaire }: { inventaire: Inventaire | null }) {
  const { donnees, erreur, chargement } = useEcran<Activite>("/activity");
  if (inventaire === null) return null;
  return (
    <BouclePanel
      inventaire={inventaire}
      activite={erreur !== null ? null : donnees}
      chargementActivite={chargement}
    />
  );
}
