// E2 plant card (DA v3, Stitch "Inventaire complet"): white illustration
// tile with the leaf tinted by État, name in Crimson Pro, italic species,
// État pill, the plant's measures in a white tile, the watering line and
// the links. The whole card is a stretched link to the fiche; the edit
// pencil sits above it.

"use client";

import Link from "next/link";
import { Icone } from "./Icone";
import { Illustration } from "./Miniature";
import { dateFrancaise, ilYAgoPourDeclaration, nombreFr } from "@/lib/format";
import { etatPlante } from "@/lib/etat";
import { motDeclaration, motMatiere } from "@/lib/mots";
import type { Plante } from "@/lib/types";

export function CartePlante({ plante, piece }: { plante: Plante; piece: string }) {
  const etat = etatPlante(plante);
  const arrose = plante.declarations["arrosage"] ?? null;
  const retard = plante.retards.length > 0;
  const lienFiche = `/plante?id=${encodeURIComponent(plante.id)}`;
  const pot = [plante.pot !== null ? `pot ${plante.pot}` : null, plante.pot_matiere !== null ? motMatiere(plante.pot_matiere) : null]
    .filter((x) => x !== null)
    .join(" ");

  return (
    <article className={`carte-plante${retard ? " carte-plante--retard" : ""}`}>
      <div className="identite">
        <Illustration espece={plante.espece} feuille={etat.feuille} illustration={plante.illustration} />
        <div style={{ minWidth: 0 }}>
          <div className="nom-ligne">
            <h2>
              <Link href={lienFiche} className="lien-etire" style={{ textDecoration: "none" }}>
                {plante.nom}
              </Link>
            </h2>
            <span className={`pastille pastille--${etat.teinte}`}>{etat.libelle}</span>
          </div>
          <span className="espece">{plante.espece}</span>
          <p className="meta">
            {piece}
            {pot !== "" && ` · ${pot}`}
          </p>
        </div>
      </div>

      {retard && (
        <div className="retard-ligne">
          {plante.retards.map((r) => (
            <span key={r.type} className="pastille pastille--retard">
              {motDeclaration(r.type)} en retard · {r.jours_retard} j
            </span>
          ))}
        </div>
      )}

      <div className="tuile seulement-desktop">
        <dl className="mesures">
          <div>
            <dt>Humidité min / cible</dt>
            <dd>
              {nombreFr(plante.resolved.air_sec)} %
              {plante.humidite_cible !== null && ` / ${nombreFr(plante.humidite_cible)} %`}
            </dd>
          </div>
          <div>
            <dt>Rythme d&apos;arrosage</dt>
            <dd>
              {plante.arrosage_frequence_jours !== null ? `≈ 1× / ${plante.arrosage_frequence_jours} j` : "—"}
            </dd>
          </div>
          <div>
            <dt>Dernier arrosage</dt>
            <dd>
              {arrose === null
                ? "non déclaré"
                : (ilYAgoPourDeclaration(arrose.date) ?? dateFrancaise(arrose.date))}
            </dd>
          </div>
        </dl>
      </div>

      <div className="pied">
        <span className="arrose seulement-mobile">
          <Icone nom="water_drop" taille={16} className="icone--bleu" />
          {arrose === null ? "Arrosage non déclaré" : `Arrosé ${ilYAgoPourDeclaration(arrose.date) ?? ""}`}
        </span>
        <Link href={lienFiche} className="lien-fiche">
          <span className="seulement-desktop">Fiche plante & Déclarer</span>
          <span className="seulement-mobile">Fiche</span>
          <Icone nom="chevron_right" taille={18} />
        </Link>
        <Link
          href={`/modifier?id=${encodeURIComponent(plante.id)}`}
          className="lien-modifier seulement-desktop"
          aria-label={`Modifier ${plante.nom}`}
        >
          <Icone nom="edit" taille={20} />
        </Link>
      </div>
    </article>
  );
}
