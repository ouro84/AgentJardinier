// E2 - Inventaire (liste) : le point d'entrée. Cartouche + sous-ligne +
// bouton « + », chips filtre, cases réglées une par plante (l'aplat EST
// l'État, le Conseil en phylactère). Desktop ≥1024px : deux colonnes de
// cases + observatoire en vis-à-vis (une seule planche, nav masquée).

"use client";

import { useMemo, useState } from "react";
import Link from "next/link";import { CasePlante } from "@/components/CasePlante";
import { Onglets } from "@/components/Onglets";
import { PlancheAttente } from "@/components/PlancheAttente";
import { useEcran } from "@/lib/hooks";
import { nombreFr } from "@/lib/format";
import type { Activite, Inventaire } from "@/lib/types";
import { BouclePanel } from "@/components/BouclePanel";

type Filtre = "toutes" | "horszone";

export default function InventairePage() {
  const { donnees, erreur, chargement } = useEcran<Inventaire>("/inventory");
  const [filtre, setFiltre] = useState<Filtre>("toutes");

  const plantesFiltrees = useMemo(() => {
    if (donnees === null) return [];
    if (filtre === "horszone") return donnees.plants.filter((p) => p.etats.ids.length > 0);
    return donnees.plants;
  }, [donnees, filtre]);

  // La première case hors zone porte le phylactère (voix de l'agent) ;
  // à défaut de plante hors zone, la première case de la planche.
  const indexPremiereHorsZone = useMemo(() => {
    const dansFiltre = plantesFiltrees.findIndex((p) => p.etats.ids.length > 0);
    return dansFiltre === -1 ? 0 : dansFiltre;
  }, [plantesFiltrees]);

  if (erreur !== null) {
    return (
      <main className="planche">
        <CartoucheInventaire donnees={null} />
        <PlancheAttente erreur={erreur} />
        <Onglets />
      </main>
    );
  }

  return (
    <main className="planche planche-accueil planche-entre">
      <div className="colonne-inventaire">
        <CartoucheInventaire donnees={donnees} />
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
                <CasePlante
                  plante={plante}
                  // Le contrat de composition : un phylactère, sur la
                  // première case hors zone de la planche.
                  phylactere={index === indexPremiereHorsZone}
                  key={plante.id}
                />
              ))}
              {plantesFiltrees.length === 0 && (
                <PlancheAttente vide="Aucune plante dans ce filtre." />
              )}
            </div>
          </>
        )}
        {donnees === null && <PlancheAttente chargement={chargement} />}
        <Onglets />
      </div>

      {/* Observatoire vis-à-vis : ne s'affiche qu'à ≥1024px (CSS). */}
      <aside className="panneau" aria-label="Observatoire Boucle">
        <BouclePanneauCharge inventaire={donnees} />
      </aside>
    </main>
  );
}

function CartoucheInventaire({ donnees }: { donnees: Inventaire | null }) {
  const piecePrincipale =
    donnees?.pieces.find((p) => p.measured) ?? donnees?.pieces[0] ?? null;
  return (
    <header className="cartouche">
      <div>
        <h1>Inventaire</h1>
        <p className="sous-ligne">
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
          <p className="sous-ligne">
            <span className={`badge badge--${donnees.meteo.type}`}>
              {donnees.meteo.type === "gel" ? "Gel" : "Canicule"}
            </span>
          </p>
        )}
      </div>
      <Link href="/nouvelle" className="bouton-karre" aria-label="Ajouter une plante" style={{ marginLeft: "auto" }}>
        +
      </Link>
    </header>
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
