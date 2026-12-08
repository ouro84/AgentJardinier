// E6 - Observatoire « Boucle » (Stitch "Observatoire de la Boucle"): the
// Mode dégradé stated once, the climate Sources per room with their
// freshness, the États per plant computed by the rules, and the recent
// activity (Déclarations, Conseils, pushed Sollicitations), plus the salon
// Relevés lumière in numbers only (M4, #20 - no image, ever). Strictly
// read-only: the UI reflects, Hermes pushes.

"use client";

import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { ClimatPieces } from "@/components/ClimatPieces";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Icone } from "@/components/Icone";
import { ICONES_SOIN } from "@/components/FeuilleDeclaration";
import { useEcran } from "@/lib/hooks";
import { ageCourt, dateCourte, ilYAgoPourDeclaration, nombreFr } from "@/lib/format";
import { etatPlante, familleSoin } from "@/lib/etat";
import { motDeclaration, motLumiere, motSollicitation } from "@/lib/mots";
import type { Activite, CategorieLumiere, EntreeActivite, Inventaire, Lumiere } from "@/lib/types";

export default function BouclePage() {
  const inventaire = useEcran<Inventaire>("/inventory");
  const activite = useEcran<Activite>("/activity");
  const inv = inventaire.donnees;
  const act = activite.donnees;
  const erreur = inventaire.erreur ?? activite.erreur;
  const maintenant = new Date();

  return (
    <Cadre
      titre="Observatoire de la Boucle"
      sousTitre="Sources, États et activité · lecture seule"
      actions={
        act !== null ? (
          <span className="etat-cycle">
            <span className={`point-vif${act.dernier_polling === null ? " point-vif--ko" : ""}`} aria-hidden="true" />
            {act.dernier_polling !== null
              ? `Dernière lecture : il y a ${ageCourt(act.dernier_polling, maintenant)}`
              : "En attente de la première lecture"}
          </span>
        ) : undefined
      }
    >
      <div className="bandeau">
        <span className="rond">
          <Icone nom="info" taille={22} />
        </span>
        <p>
          <b>Mode dégradé.</b> Aucun capteur dans la terre des pots : la Boucle déduit l&apos;État de
          chaque plante du climat de sa pièce, de la météo et de tes Déclarations d&apos;entretien.
        </p>
      </div>

      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {erreur === null && (inv === null || act === null) && <FeuilleAttente chargement />}

      {inv !== null && act !== null && (
        <>
          <div className="grille-observatoire">
            <section className="carte" aria-labelledby="titre-sources">
              <div className="carte-tete">
                <Icone nom="sensors" taille={24} />
                <h2 id="titre-sources">Sources climat</h2>
                <span className="meta">
                  {inv.pieces.filter((p) => p.measured && !p.estimee).length} pièces mesurées
                </span>
              </div>
              <ClimatPieces inventaire={inv} />
              <ul className="liste-etats" style={{ marginTop: 16 }}>
                {act.sources.map((s) => (
                  <li key={s.entity_id}>
                    <span className={`point-vif${s.ok ? "" : " point-vif--ko"}`} aria-hidden="true" />
                    <span style={{ flex: 1, minWidth: 0 }}>{s.label}</span>
                    <span className="mono douce" style={{ fontSize: 12.5 }}>
                      {s.last_snapshot === null
                        ? "aucune mesure"
                        : `${s.ok ? "ok" : "à revoir"} · il y a ${ageCourt(s.last_snapshot, maintenant)}`}
                    </span>
                  </li>
                ))}
              </ul>
            </section>

            <section className="carte" aria-labelledby="titre-etats">
              <div className="carte-tete">
                <Icone nom="grid_view" taille={24} />
                <h2 id="titre-etats">États par plante</h2>
                <span className="meta">
                  {inv.compteurs.hors_zone} hors zone / {inv.compteurs.plantes}
                </span>
              </div>
              <div className="defile-x seulement-desktop">
                <table className="tableau-etats">
                  <thead>
                    <tr>
                      <th scope="col">Plante</th>
                      <th scope="col">Pièce</th>
                      <th scope="col">État</th>
                      <th scope="col">Dernier arrosage</th>
                      <th scope="col">Entretien</th>
                    </tr>
                  </thead>
                  <tbody>
                    {inv.plants.map((p) => {
                      const etat = etatPlante(p);
                      const arrose = p.declarations["arrosage"] ?? null;
                      return (
                        <tr key={p.id}>
                          <td>
                            <Link href={`/plante?id=${encodeURIComponent(p.id)}`}>{p.nom}</Link>
                          </td>
                          <td className="douce">
                            {inv.pieces.find((x) => x.entity_id === p.piece)?.label ?? p.piece}
                          </td>
                          <td>
                            <span className={`pastille pastille--${etat.teinte}`}>{etat.libelle}</span>
                          </td>
                          <td className="douce">
                            {arrose === null ? "non déclaré" : `Arrosé ${ilYAgoPourDeclaration(arrose.date) ?? ""}`}
                          </td>
                          <td>
                            {p.retards.length === 0 ? (
                              <span className="douce">À jour</span>
                            ) : (
                              p.retards.map((r) => (
                                <span key={r.type} className="pastille pastille--retard">
                                  {motDeclaration(r.type)} · {r.jours_retard} j
                                </span>
                              ))
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <ul className="liste-etats seulement-mobile">
                {inv.plants.map((p) => {
                  const etat = etatPlante(p);
                  return (
                    <li key={p.id}>
                      <Link href={`/plante?id=${encodeURIComponent(p.id)}`}>
                        {p.nom}
                        <small>
                          {inv.pieces.find((x) => x.entity_id === p.piece)?.label ?? p.piece}
                          {p.retards.map((r) => ` · ${motDeclaration(r.type)} en retard ${r.jours_retard} j`).join("")}
                        </small>
                      </Link>
                      <span className={`pastille pastille--${etat.teinte}`}>{etat.libelle}</span>
                    </li>
                  );
                })}
              </ul>
            </section>
          </div>

          <CarteLumiere lumiere={act.lumiere} maintenant={maintenant} />

          <section className="carte" aria-labelledby="titre-activite">
            <div className="carte-tete">
              <Icone nom="history" taille={24} />
              <h2 id="titre-activite">Activité récente</h2>
              <Link href="/journal" className="lien-action">
                Journal de pertinence
                <Icone nom="chevron_right" taille={18} />
              </Link>
            </div>
            {act.entrees.length === 0 ? (
              <FeuilleAttente vide="Pas encore d'activité dans la Boucle." />
            ) : (
              <ul className="entrees">
                {act.entrees.map((e, i) => (
                  <EntreeBoucle entree={e} key={`${e.type}-${e.date}-${i}`} />
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </Cadre>
  );
}

function EntreeBoucle({ entree }: { entree: EntreeActivite }) {
  const declaration = entree.type === "declaration";
  const titre = declaration
    ? motDeclaration(entree.label)
    : entree.type === "conseil"
      ? "Conseil de l'agent"
      : `Sollicitation · ${motSollicitation(entree.label)}`;
  const rond = declaration ? familleSoin(entree.label) : "agent";
  const icone = declaration ? (ICONES_SOIN[entree.label] ?? "check") : entree.type === "conseil" ? "psychology" : "forum";
  return (
    <li className="entree" style={{ alignItems: "flex-start" }}>
      <span className={`rond rond--${rond}`}>
        <Icone nom={icone} taille={20} />
      </span>
      <span className="texte">
        <strong>
          {titre}
          {entree.plante !== null && ` · ${entree.plante}`}
        </strong>
        {entree.texte !== null &&
          (declaration ? (
            <span>« {entree.texte} »</span>
          ) : (
            <span style={{ fontStyle: "italic" }}>{entree.texte}</span>
          ))}
      </span>
      <span className="quand">{dateCourte(entree.date)}</span>
    </li>
  );
}

const ORDRE_LUMIERE: CategorieLumiere[] = ["naturelle", "artificielle", "sombre", "indisponible"];

function CarteLumiere({ lumiere, maintenant }: { lumiere: Lumiere; maintenant: Date }) {
  const dernier = lumiere.dernier;
  const jour = lumiere.sur_24h;
  return (
    <section className="carte" aria-labelledby="titre-lumiere">
      <div className="carte-tete">
        <Icone nom="sensors" taille={24} />
        <h2 id="titre-lumiere">Lumière · salon</h2>
        <span className="meta">{jour.releves} relevés sur 24 h</span>
      </div>
      {dernier === null ? (
        <FeuilleAttente vide="Pas encore de Relevé lumière." />
      ) : (
        <ul className="liste-etats">
          <li>
            <span
              className={`point-vif${dernier.lumiere === "indisponible" ? " point-vif--ko" : ""}`}
              aria-hidden="true"
            />
            <span style={{ flex: 1, minWidth: 0 }}>Dernier relevé : {motLumiere(dernier.lumiere)}</span>
            <span className="mono douce" style={{ fontSize: 12.5 }}>
              {dernier.luminance !== null ? `luminance ${nombreFr(dernier.luminance)} · ` : ""}
              il y a {ageCourt(dernier.horodatage, maintenant)}
            </span>
          </li>
          {ORDRE_LUMIERE.map((categorie) => (
            <li key={categorie}>
              <span style={{ flex: 1, minWidth: 0 }}>{motLumiere(categorie)}</span>
              <span className="mono douce" style={{ fontSize: 12.5 }}>
                {jour.par_type[categorie]} h sur 24 h
              </span>
            </li>
          ))}
          <li>
            <span style={{ flex: 1, minWidth: 0 }}>Luminance moyenne des heures éclairées</span>
            <span className="mono douce" style={{ fontSize: 12.5 }}>
              {jour.luminance_moyenne_eclairee !== null
                ? `${nombreFr(jour.luminance_moyenne_eclairee)} / 255 (relative)`
                : "—"}
            </span>
          </li>
        </ul>
      )}
    </section>
  );
}
