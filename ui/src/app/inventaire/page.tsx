// E2 - Inventaire (Stitch "Inventaire complet"): the plants and their
// requirements. Filters by room (from the measured rooms) and hors zone;
// one card per plant. "Préremplir par photo" is shown but disabled until
// M4 (the photo Source does not exist yet).

"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { CartePlante } from "@/components/CartePlante";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Icone } from "@/components/Icone";
import { useEcran } from "@/lib/hooks";
import { nombreFr } from "@/lib/format";
import type { Inventaire } from "@/lib/types";

type Filtre = { type: "toutes" } | { type: "horszone" } | { type: "piece"; piece: string };

export default function InventairePage() {
  const { donnees, erreur, chargement } = useEcran<Inventaire>("/inventory");
  const [filtre, setFiltre] = useState<Filtre>({ type: "toutes" });

  const plantes = useMemo(() => {
    if (donnees === null) return [];
    if (filtre.type === "horszone") return donnees.plants.filter((p) => p.etats.ids.length > 0);
    if (filtre.type === "piece") return donnees.plants.filter((p) => p.piece === filtre.piece);
    return donnees.plants;
  }, [donnees, filtre]);

  const libellePiece = (id: string) => donnees?.pieces.find((p) => p.entity_id === id)?.label ?? id;
  const piecesAvecPlantes =
    donnees?.pieces.filter((p) => donnees.plants.some((pl) => pl.piece === p.entity_id)) ?? [];

  return (
    <Cadre
      titre="Inventaire"
      sousTitre={
        donnees === null
          ? "Lecture de l'Inventaire…"
          : `${donnees.compteurs.plantes} plantes suivies · ${donnees.compteurs.hors_zone} hors zone`
      }
      actions={
        <>
          <button type="button" className="bouton bouton--second seulement-desktop" disabled aria-describedby="photo-m4">
            <Icone nom="photo_camera" taille={20} />
            Préremplir par photo
            <span className="etiquette-m4" id="photo-m4">
              Bientôt
            </span>
          </button>
          <Link href="/nouvelle" className="bouton" aria-label="Ajouter une plante">
            <Icone nom="add" taille={22} />
            <span className="libelle-long">Ajouter une plante</span>
          </Link>
        </>
      }
    >
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {donnees === null && erreur === null && <FeuilleAttente chargement={chargement} />}
      {donnees !== null && (
        <>
          <div className="barre-filtres">
            <div className="filtres" role="group" aria-label="Filtrer l'Inventaire">
              <span className="libelle-filtres">Pièces :</span>
              <button
                type="button"
                className="puce"
                aria-pressed={filtre.type === "toutes"}
                onClick={() => setFiltre({ type: "toutes" })}
              >
                {filtre.type === "toutes" && <Icone nom="check" taille={18} />}
                Toutes ({donnees.compteurs.plantes})
              </button>
              {piecesAvecPlantes.map((p) => {
                const actif = filtre.type === "piece" && filtre.piece === p.entity_id;
                return (
                  <button
                    type="button"
                    key={p.entity_id}
                    className="puce"
                    aria-pressed={actif}
                    onClick={() => setFiltre({ type: "piece", piece: p.entity_id })}
                  >
                    {actif && <Icone nom="check" taille={18} />}
                    {p.label} ({donnees.plants.filter((pl) => pl.piece === p.entity_id).length})
                  </button>
                );
              })}
              <button
                type="button"
                className="puce"
                aria-pressed={filtre.type === "horszone"}
                onClick={() => setFiltre({ type: "horszone" })}
              >
                {filtre.type === "horszone" && <Icone nom="check" taille={18} />}
                Hors zone ({donnees.compteurs.hors_zone})
              </button>
            </div>
            <p className="note-regle">
              <Icone nom="info" taille={18} />
              Les seuils sont des données révisables, jamais de la logique figée.
            </p>
          </div>

          {plantes.length === 0 ? (
            <FeuilleAttente vide="Aucune plante dans ce filtre." />
          ) : (
            <div className="grille-plantes">
              {plantes.map((plante) => (
                <CartePlante key={plante.id} plante={plante} piece={libellePiece(plante.piece)} />
              ))}
            </div>
          )}

          <button type="button" className="bouton bouton--second bouton--plein seulement-mobile" disabled>
            <Icone nom="photo_camera" taille={20} />
            Préremplir une plante par photo
            <span className="etiquette-m4">Bientôt</span>
          </button>

          {donnees.pieces.some((p) => p.measures.humidity !== null) && (
            <p className="douce seulement-desktop" style={{ fontSize: 13 }}>
              Climat relevé :{" "}
              {donnees.pieces
                .filter((p) => p.measures.humidity !== null)
                .map(
                  (p) =>
                    `${p.label} ${nombreFr(p.measures.humidity ?? 0)} %${p.measures.temperature !== null ? ` · ${nombreFr(p.measures.temperature)} °C` : ""}`,
                )
                .join(" — ")}
            </p>
          )}
        </>
      )}
    </Cadre>
  );
}
