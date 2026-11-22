// E6 - Observatoire « Boucle » : Sources vives (la Boucle tourne), États
// par plante, activité récente. Lecture seule stricte : l'UI reflète,
// Hermes pousse. Utilisé en panneau vis-à-vis (desktop) et en page
// pleine (mobile). Les Conseils se lisent en annotation graphite ; les
// notes d'Arnaud restent entre guillemets, à l'encre.

"use client";

import Link from "next/link";
import { FeuilleAttente } from "./FeuilleAttente";
import { ageCourt, dateCourte } from "@/lib/format";
import { motDeclaration, motSollicitation } from "@/lib/mots";
import type { Activite, Inventaire } from "@/lib/types";

function pointSource(ok: boolean): string {
  return ok ? "ok" : "à revoir";
}

export function BouclePanel({
  inventaire,
  activite,
  chargementActivite,
}: {
  inventaire: Inventaire | null;
  activite: Activite | null;
  chargementActivite: boolean;
}) {
  const maintenant = new Date();
  const dernierPolling =
    activite !== null && activite.dernier_polling !== null
      ? `Dernière lecture des Sources : ${ageCourt(activite.dernier_polling, maintenant)}`
      : null;

  return (
    <div>
      <header className="entete">
        <div>
          <h1>Boucle</h1>
          <p className="compteur">
            {dernierPolling !== null
              ? `${dernierPolling} · la Boucle tourne`
              : "La Boucle attend sa première lecture"}
          </p>
        </div>
      </header>

      <FeuilleAttente chargement={inventaire === null || chargementActivite} />
      {inventaire !== null && activite !== null && (
        <>
          <section className="section" aria-label="Sources">
            <h2 className="titre-section">Sources</h2>
            <dl>
              {activite.sources.map((source) => (
                <div className="ligne" key={source.entity_id}>
                  <dt>
                    <span
                      className="point"
                      style={{
                        display: "inline-block",
                        background: source.ok ? "var(--vert)" : "var(--rouge)",
                      }}
                    />{" "}
                    {source.label}
                  </dt>
                  <dd>
                    <span className="mono" style={{ fontSize: 12 }}>
                      {source.last_snapshot !== null
                        ? `${pointSource(source.ok)} · ${ageCourt(source.last_snapshot, maintenant)}`
                        : "aucune mesure"}
                    </span>
                  </dd>
                </div>
              ))}
            </dl>
            {inventaire.meteo.type !== null && (
              <p className="descriptif">
                <span className={`badge badge--${inventaire.meteo.type}`}>
                  {inventaire.meteo.type === "gel" ? "Gel" : "Canicule"}
                </span>{" "}
                {inventaire.meteo.temperature !== null &&
                  `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(inventaire.meteo.temperature)} °C relevés`}
              </p>
            )}
          </section>

          <section className="section" aria-label="États des plantes">
            <h2 className="titre-section">États</h2>
            <dl>
              {inventaire.plants.map((plante) => (
                <div className="ligne" key={plante.id}>
                  <dt>
                    <Link href={`/plante?id=${encodeURIComponent(plante.id)}`}>
                      {plante.nom}
                    </Link>
                  </dt>
                  <dd>
                    {plante.etats.labels.length === 0
                      ? "Ok"
                      : plante.etats.labels.join(" · ")}
                  </dd>
                </div>
              ))}
            </dl>
          </section>

          <section className="section" aria-label="Activité récente">
            <h2 className="titre-section">Activité récente</h2>
            <ul style={{ listStyle: "none" }}>
              {activite.entrees.map((entree, index) => (
                <li className="descriptif" key={`${entree.type}-${entree.date}-${index}`}>
                  <span
                    className="point"
                    style={{
                      background: couleurEntree(entree.type),
                      display: "inline-block",
                    }}
                  />{" "}
                  <strong>{dateCourte(entree.date)}</strong> — {motEntree(entree)}
                  {entree.plante !== null && ` · ${entree.plante}`}
                  {entree.texte !== null &&
                    /* L'annotation graphite est la voix de l'agent : les
                       textes des Sollicitations et des Conseils y vivent,
                       jamais les notes d'Arnaud (ses Déclarations). */
                    (entree.type === "declaration" ? (
                      <span style={{ display: "block", color: "var(--encre)" }}>
                        « {entree.texte} »
                      </span>
                    ) : (
                      <span className="annotation">{entree.texte}</span>
                    ))}
                </li>
              ))}
              {activite.entrees.length === 0 && (
                <li className="descriptif">Pas encore d&apos;activité.</li>
              )}
            </ul>
          </section>

          <p className="section">
            <Link href="/journal" className="retour">
              Journal de pertinence
            </Link>
          </p>
        </>
      )}
    </div>
  );
}

function couleurEntree(type: string): string {
  if (type === "declaration") return "var(--vert)";
  if (type === "conseil") return "var(--graphite)";
  return "var(--ocre-vif)";
}

function motEntree(entree: { type: string; label: string }): string {
  if (entree.type === "declaration") return motDeclaration(entree.label);
  if (entree.type === "conseil") return "Conseil";
  return motSollicitation(entree.label);
}
