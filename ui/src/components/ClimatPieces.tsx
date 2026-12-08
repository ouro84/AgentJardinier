// Climate per room (Sources Airzone + MET): temperature and humidity per
// measured room, the plants it hosts, the room pill taken from its first
// hors-zone plant, and the outdoor weather. Shared by the Tableau de bord
// and the observatoire Boucle.

import { Icone } from "./Icone";
import { nombreFr } from "@/lib/format";
import { etatPlante } from "@/lib/etat";
import type { Inventaire, Plante } from "@/lib/types";

function plantesDeLaPiece(inventaire: Inventaire, piece: string): Plante[] {
  return inventaire.plants.filter((p) => p.piece === piece);
}

export function ClimatPieces({ inventaire }: { inventaire: Inventaire }) {
  return (
    <div className="pieces">
      {inventaire.pieces.map((piece) => {
        const plantes = plantesDeLaPiece(inventaire, piece.entity_id);
        const horsZone = plantes.find((p) => p.etats.ids.length > 0);
        const etat = horsZone !== undefined ? etatPlante(horsZone) : null;
        return (
          <div className="tuile" key={piece.entity_id}>
            <div className="piece-tete">
              <h3>{piece.label}</h3>
              {plantes.length === 0 ? (
                <span className="pastille pastille--neutre">Aucune plante</span>
              ) : !piece.measured ? (
                <span className="pastille pastille--neutre">Pas de mesure</span>
              ) : etat !== null ? (
                <span className={`pastille pastille--${etat.teinte}`}>{etat.libelle}</span>
              ) : (
                <span className="pastille pastille--ok">Dans la zone</span>
              )}
            </div>
            <div className="mesures-piece">
              <div className="mesure">
                <span>{piece.estimee ? "Température estimée" : "Température"}</span>
                <b>{piece.measures.temperature !== null ? `${nombreFr(piece.measures.temperature)} °C` : "—"}</b>
              </div>
              <div className="mesure">
                <span>{piece.estimee ? "Humidité estimée" : "Humidité"}</span>
                <b>{piece.measures.humidity !== null ? `${nombreFr(piece.measures.humidity)} %` : "—"}</b>
              </div>
            </div>
            {plantes.length > 0 && (
              <p className="hebergees">Plantes : {plantes.map((p) => p.nom).join(", ")}</p>
            )}
          </div>
        );
      })}
      {inventaire.meteo.temperature !== null && (
        <div className="meteo">
          <Icone nom="cloud" taille={24} />
          <span className="texte">
            <strong>Météo extérieure</strong>
            <span>{nombreFr(inventaire.meteo.temperature)} °C relevés</span>
          </span>
          {inventaire.meteo.type !== null && (
            <span className={`pastille pastille--${inventaire.meteo.type}`}>
              {inventaire.meteo.type === "gel" ? "Gel" : "Canicule"}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
