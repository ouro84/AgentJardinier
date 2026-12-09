// E2 - Inventaire (Stitch "Inventaire complet"): the plants and their
// requirements. Filters by room (from the measured rooms) and hors zone;
// a search box (name, species, room) narrows the cards; one card per plant. Adding a plant goes through the photo flow
// (/nouvelle, issue #21).

"use client";

import { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { CartePlante } from "@/components/CartePlante";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Icone } from "@/components/Icone";
import { SelecteurStyle } from "@/components/SelecteurStyle";
import { useEcran } from "@/lib/hooks";
import { nombreFr } from "@/lib/format";
import { plantCorrespond } from "@/lib/recherche";
import type { Inventaire } from "@/lib/types";

type Filtre = { type: "toutes" } | { type: "horszone" } | { type: "piece"; piece: string };

export default function InventairePage() {
  const { donnees, erreur, chargement } = useEcran<Inventaire>("/inventory");
  const [filtre, setFiltre] = useState<Filtre>({ type: "toutes" });
  const [requete, setRequete] = useState("");

  const libellePiece = useCallback(
    (id: string) => donnees?.pieces.find((p) => p.entity_id === id)?.label ?? id,
    [donnees],
  );

  const plantes = useMemo(() => {
    if (donnees === null) return [];
    let liste = donnees.plants;
    if (filtre.type === "horszone") liste = liste.filter((p) => p.etats.ids.length > 0);
    if (filtre.type === "piece") liste = liste.filter((p) => p.piece === filtre.piece);
    return liste.filter((p) => plantCorrespond(p, requete, libellePiece));
  }, [donnees, filtre, requete, libellePiece]);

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
        <Link href="/nouvelle" className="bouton" aria-label="Ajouter une plante par photo">
          <Icone nom="photo_camera" taille={20} />
          <span className="libelle-long">Ajouter une plante</span>
        </Link>
      }
    >
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {donnees === null && erreur === null && <FeuilleAttente chargement={chargement} />}
      {donnees !== null && (
        <>
          <div className="seulement-mobile">
            <SelecteurStyle />
          </div>

          <label className="champ-recherche">
            <Icone nom="search" taille={20} />
            <input
              type="search"
              value={requete}
              onChange={(e) => setRequete(e.target.value)}
              placeholder="Rechercher une plante, une espèce, une pièce"
              aria-label="Rechercher dans l'Inventaire"
              autoComplete="off"
            />
          </label>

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
              Les seuils viennent de la fiche sourcée de chaque espèce ; tu peux les ajuster plante par plante.
            </p>
          </div>

          {plantes.length === 0 ? (
            <FeuilleAttente
              vide={requete.trim() === "" ? "Aucune plante dans ce filtre." : `Aucune plante ne correspond à « ${requete.trim()} ».`}
            />
          ) : (
            <div className="grille-plantes">
              {plantes.map((plante) => (
                <CartePlante key={plante.id} plante={plante} piece={libellePiece(plante.piece)} />
              ))}
            </div>
          )}

          <Link href="/nouvelle" className="bouton bouton--second bouton--plein seulement-mobile">
            <Icone nom="photo_camera" taille={20} />
            Ajouter une plante par photo
          </Link>

          {donnees.pieces.some((p) => p.measures.humidity !== null) && (
            <p className="douce seulement-desktop" style={{ fontSize: 13 }}>
              Climat relevé :{" "}
              {donnees.pieces
                .filter((p) => p.measures.humidity !== null)
                .map(
                  (p) =>
                    `${p.label}${p.estimee ? " (estimée)" : ""} ${nombreFr(p.measures.humidity ?? 0)} %${p.measures.temperature !== null ? ` · ${nombreFr(p.measures.temperature)} °C` : ""}`,
                )
                .join(" — ")}
            </p>
          )}
        </>
      )}
    </Cadre>
  );
}
