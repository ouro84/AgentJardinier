// E3 - Fiche plante : identité enrichie (Q13), État courant, actions
// rapides (E5), exigences de l'Inventaire avec la marque d'héritage
// espèce > pièce > défaut, le rythme dérivé du calendrier, l'historique
// fusionné — tampons datés pour les Déclarations d'Arnaud, annotations
// graphite pour les Conseils de l'agent.

"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ModalDeclaration } from "@/components/ModalDeclaration";
import { Miniature } from "@/components/Miniature";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Onglets } from "@/components/Onglets";
import { apiFetch } from "@/lib/api";
import { estAuthentifie } from "@/lib/auth";
import { dateAcquisitionFr, dateFrancaise, nombreFr } from "@/lib/format";
import { majuscule, motDeclaration, motMatiere, classeTampon } from "@/lib/mots";
import { useEcran } from "@/lib/hooks";
import type { Fiche, Inventaire } from "@/lib/types";

const PRIORITE_ETAT = ["air_sec", "air_humide", "froid", "chaud"];

const SOURCE_MOTS: Record<string, string> = {
  plante: "plante",
  piece: "pièce",
  defaut: "défaut",
};

function FichePageInterne() {
  const router = useRouter();
  const parametres = useSearchParams();
  const id = parametres.get("id") ?? "";
  const inventaire = useEcran<Inventaire>("/inventory");
  const [fiche, setFiche] = useState<Fiche | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);
  const [typeDeclare, setTypeDeclare] = useState<string | null>(null);
  const [typeConfirme, setTypeConfirme] = useState<string | null>(null);
  const [confirme, setConfirme] = useState<string | null>(null);

  function recharger() {
    apiFetch<Fiche>(`/inventory/plants/${encodeURIComponent(id)}`)
      .then((corps) => {
        setFiche(corps);
        setChargement(false);
      })
      .catch((e: unknown) => {
        setErreur(e instanceof Error ? e.message : "Erreur inconnue");
        setChargement(false);
      });
  }

  useEffect(() => {
    if (!estAuthentifie()) {
      router.replace("/connexion");
      return;
    }
    if (id === "") {
      router.replace("/");
      return;
    }
    recharger();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, router]);

  const plante = fiche?.plante ?? null;
  const etat = plante === null ? undefined : PRIORITE_ETAT.find((s) => plante.etats.ids.includes(s));
  const retard = plante !== null && plante.retards.length > 0;
  const fond = retard ? "retard" : etat !== undefined ? "hors" : "ok";

  return (
    <main className="folio feuille-entre">
      <div className="entete">
        <Link href="/" className="retour" aria-label="Retour à l'Inventaire">
          ←
        </Link>
        <div>
          <h1>{plante?.nom ?? "…"}</h1>
          <p className="compteur">
            {plante !== null && (
              <>
                <span className="espece" style={{ margin: 0, fontSize: 12 }}>
                  {plante.espece}
                </span>
                {plante.pot !== null &&
                  ` · pot ${plante.pot}${plante.pot_matiere !== null ? ` (${motMatiere(plante.pot_matiere)})` : ""}`}
                {plante.emplacement !== null && ` · ${plante.emplacement}`}
              </>
            )}
          </p>
        </div>
      </div>

      <FeuilleAttente chargement={chargement} erreur={erreur} />
      {plante !== null && (
        <>
          <div className={`plaque plaque--${fond}${etat !== undefined ? ` plaque--${etat}` : ""} section`} style={{ marginTop: 14, gridTemplateColumns: "44px minmax(0, 1fr)" }}>
            <Miniature espece={plante.espece} />
            <span className="texte">
              <p className="etat-ligne">
                <span className="point" />
                {plante.etats.labels.length === 0
                  ? "Ok"
                  : plante.etats.labels
                      .map((mot, i) => (i === 0 ? majuscule(mot) : mot))
                      .join(" · ")}
                {plante.retards.map((r) => (
                  <span key={r.type} className="badge badge--retard">
                    Retard {r.type} · {r.jours} j
                  </span>
                ))}
              </p>
              {plante.conseil !== null && (
                <span className="annotation">
                  <b>Annotation de l&apos;agent · {dateFrancaise(plante.conseil.horodatage)}</b>
                  {plante.conseil.texte}
                </span>
              )}
            </span>
          </div>

          <section className="section" aria-label="Actions rapides">
            <h2 className="titre-section">Déclarer</h2>
            <div className="actions">
              {["arrosage", "rempotage", "taille", "bouturage", "engrais"].map((type) => (
                <button
                  type="button"
                  className="action"
                  key={type}
                  onClick={() => {
                    setConfirme(null);
                    setTypeDeclare(type);
                  }}
                >
                  {type === "arrosage" && "Arrosage"}
                  {type === "rempotage" && "Rempotage"}
                  {type === "taille" && "Taille"}
                  {type === "bouturage" && "Bouturage"}
                  {type === "engrais" && "Engrais"}
                </button>
              ))}
            </div>
            {confirme !== null && typeConfirme !== null && (
              <p className="confirmation">
                <span className={`tampon tampon-tombe ${classeTampon(typeConfirme)}`}>
                  {motDeclaration(typeConfirme)} · {dateFrancaise(new Date().toISOString())}
                </span>
                {confirme}
              </p>
            )}
          </section>

          <section className="section" aria-label="Identité de la plante">
            <h2 className="titre-section">Identité</h2>
            <dl>
              <div className="ligne">
                <dt>Pièce</dt>
                <dd>
                  {inventaire.donnees?.pieces.find((p) => p.entity_id === plante.piece)?.label ??
                    plante.piece}
                </dd>
              </div>
              {plante.emplacement !== null && (
                <div className="ligne">
                  <dt>Emplacement</dt>
                  <dd>{plante.emplacement}</dd>
                </div>
              )}
              {plante.pot !== null && (
                <div className="ligne">
                  <dt>Pot</dt>
                  <dd>
                    {plante.pot}
                    {plante.pot_matiere !== null && ` · ${motMatiere(plante.pot_matiere)}`}
                  </dd>
                </div>
              )}
              {plante.date_acquisition !== null && (
                <div className="ligne">
                  <dt>Acquise le</dt>
                  <dd>{dateAcquisitionFr(plante.date_acquisition)}</dd>
                </div>
              )}
              {plante.substrat !== null && (
                <div className="ligne">
                  <dt>Substrat</dt>
                  <dd>{plante.substrat}</dd>
                </div>
              )}
              {plante.humidite_cible !== null && (
                <div className="ligne">
                  <dt>Humidité cible</dt>
                  <dd>{nombreFr(plante.humidite_cible)} %</dd>
                </div>
              )}
              <div className="ligne">
                <dt>Rythme d&apos;arrosage</dt>
                <dd>≈ 1× / {plante.arrosage_frequence_jours} j (saison)</dd>
              </div>
            </dl>
          </section>

          <section className="section" aria-label="Exigences de l'Inventaire">
            <h2 className="titre-section">Exigences (Inventaire)</h2>
            <dl>
              {(
                [
                  ["air_sec", `Air sec min ${nombreFr(plante.resolved.air_sec)} %`],
                  ["air_humide", `Air humide max ${nombreFr(plante.resolved.air_humide)} %`],
                  ["froid", `Froid min ${nombreFr(plante.resolved.froid)} °C`],
                  ["chaud", `Chaud max ${nombreFr(plante.resolved.chaud)} °C`],
                ] as const
              ).map(([cle, texte]) => (
                <div className="ligne" key={cle}>
                  <dt>{texte}</dt>
                  <dd className="source-mot">{SOURCE_MOTS[plante.exigences[cle].source]}</dd>
                </div>
              ))}
              <div className="ligne">
                <dt>Lumière</dt>
                <dd>{plante.lumiere}</dd>
              </div>
              <div className="ligne">
                <dt>Groupe</dt>
                <dd>{plante.groupe}</dd>
              </div>
            </dl>
            <p className="descriptif">
              <b>Arrosage</b> — {plante.arrosage}
            </p>
            <p className="descriptif">
              <b>Saisonnalité</b> — {plante.saisonnalite}
            </p>
            {plante.note !== null && (
              <p className="descriptif">
                <b>Note</b> — {plante.note}
              </p>
            )}
          </section>

          <section className="section" aria-label="Historique">
            <h2 className="titre-section">
              Historique{fiche !== null && fiche.total > 0 ? ` (${fiche.total})` : ""}
            </h2>
            <ul style={{ listStyle: "none" }}>
              {(fiche?.historique ?? []).map((entree, index) => (
                <li className="descriptif" key={`${entree.date}-${index}`} style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
                  {entree.type === "declaration" ? (
                    <>
                      <span className={`tampon ${classeTampon(entree.declaration_type ?? "")}`} style={{ marginTop: 2, flex: "none" }}>
                        {motDeclaration(entree.declaration_type ?? "")} · {dateFrancaise(entree.date)}
                      </span>
                      <span style={{ paddingTop: 2 }}>
                        {entree.note !== null && `« ${entree.note} »`}
                      </span>
                    </>
                  ) : (
                    <span className="annotation" style={{ marginTop: 0 }}>
                      <b>Conseil · {dateFrancaise(entree.date)}</b>
                      {entree.texte}
                    </span>
                  )}
                </li>
              ))}
              {(fiche?.historique.length ?? 0) === 0 && (
                <li className="descriptif">Rien encore dans l&apos;historique.</li>
              )}
            </ul>
          </section>

          <p className="section" style={{ display: "flex", gap: 10 }}>
            <Link href={`/modifier?id=${encodeURIComponent(plante.id)}`} className="retour">
              Modifier
            </Link>
          </p>
        </>
      )}

      {typeDeclare !== null && plante !== null && (
        <ModalDeclaration
          planteId={plante.id}
          planteNom={plante.nom}
          type={typeDeclare}
          onClose={() => setTypeDeclare(null)}
          onValide={() => {
            setTypeConfirme(typeDeclare);
            setTypeDeclare(null);
            const libelles: Record<string, string> = {
              arrosage: "Arrosage",
              rempotage: "Rempotage",
              taille: "Taille",
              bouturage: "Bouturage",
              engrais: "Engrais",
            };
            setConfirme(`Déclaré : ${libelles[typeDeclare] ?? typeDeclare}.`);
            recharger();
          }}
        />
      )}

      <Onglets />
    </main>
  );
}

export default function FichePage() {
  // useSearchParams needs a Suspense boundary under static export.
  return (
    <Suspense fallback={<main className="folio"><FeuilleAttente chargement /></main>}>
      <FichePageInterne />
    </Suspense>
  );
}
