// E3 - Fiche plante : identité, État courant, actions rapides (E5),
// exigences telles qu'écrites dans l'Inventaire (avec la marque
// d'héritage espèce > pièce > défaut), historique fusionné
// Déclarations + Conseils, antichronologique.

"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ModalDeclaration } from "@/components/ModalDeclaration";
import { Miniature } from "@/components/Miniature";
import { PlancheAttente } from "@/components/PlancheAttente";
import { Onglets } from "@/components/Onglets";
import { apiFetch } from "@/lib/api";
import { estAuthentifie } from "@/lib/auth";
import { dateCourte, nombreFr } from "@/lib/format";
import { majuscule, motDeclaration } from "@/lib/mots";
import type { Fiche } from "@/lib/types";

const PRIORITE_FOND = ["air_sec", "air_humide", "froid", "chaud"];

const SOURCE_MOTS: Record<string, string> = {
  plante: "plante",
  piece: "pièce",
  defaut: "défaut",
};

function FichePageInterne() {
  const router = useRouter();
  const parametres = useSearchParams();
  const id = parametres.get("id") ?? "";
  const [fiche, setFiche] = useState<Fiche | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);
  const [typeDeclare, setTypeDeclare] = useState<string | null>(null);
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
  const fond = plante === null ? "ok" : (PRIORITE_FOND.find((s) => plante.etats.ids.includes(s)) ?? "ok");

  return (
    <main className="planche planche-entre">
      <div className="cartouche">
        <Link href="/" className="retour" aria-label="Retour à l'Inventaire">
          ←
        </Link>
        <div>
          <h1>{plante?.nom ?? "…"}</h1>
          <p className="sous-ligne">
            {plante !== null && (
              <>
                {plante.espece}
                {plante.pot !== null && ` · pot ${plante.pot}`}
              </>
            )}
          </p>
        </div>
      </div>

      <PlancheAttente chargement={chargement} erreur={erreur} />
      {plante !== null && (
        <>
          <div className={`case case--${fond} section`} style={{ marginTop: 12 }}>
            <Miniature espece={plante.espece} />
            <span className="texte">
              <p className="etat">
                <span className="point" />
                {plante.etats.labels.length === 0
                  ? "Ok"
                  : plante.etats.labels
                      .map((mot, i) => (i === 0 ? majuscule(mot) : mot))
                      .join(" · ")}
                {plante.retards.map((retard) => (
                  <span key={retard.type} className="badge badge--retard">
                    Retard {retard.type} · {retard.jours} j
                  </span>
                ))}
              </p>
              {plante.conseil !== null && (
                <span className="phylactere" style={{ display: "block" }}>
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
            {confirme !== null && <p className="confirmation">{confirme}</p>}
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
                <li className="descriptif" key={`${entree.date}-${index}`}>
                  <strong>{dateCourte(entree.date)}</strong> —{" "}
                  {entree.type === "declaration"
                    ? `Déclaration : ${motDeclaration(entree.declaration_type ?? "")}${
                        entree.note !== null ? ` (${entree.note})` : ""
                      }`
                    : `Conseil : ${entree.texte}`}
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
    <Suspense fallback={<main className="planche"><PlancheAttente chargement /></main>}>
      <FichePageInterne />
    </Suspense>
  );
}
