// E4 - Ajouter une plante par photo (issue #21 PR C, shape brief validated
// 2026-11-29, ADR 0008). One page that unfolds: photo -> up to three species
// -> room -> suggested name -> the sourced Fiche espèce (read-only, with an
// "Ajuster" disclosure for the plant's own thresholds) -> save. No fiche:
// the plant is saved as an Ébauche. The photo is resized in the browser and
// never kept. If no candidate fits or the vision is down: retake a photo.

"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Icone } from "./Icone";
import { ApiError, apiPost } from "@/lib/api";
import { dimensionsReduites, motConfiance, nomSuggere, pieceParDefaut } from "@/lib/ajout";
import { hoteUrl, nombreFr } from "@/lib/format";
import type { AnalysePhoto, CandidatPhoto, Inventaire, PlantInput } from "@/lib/types";
import { erreurApi, lireNombre, validerPlante, type ErreursPlante } from "@/lib/validation";

const SEUILS = [
  ["air_sec", "Air sec · min", "% HR"],
  ["air_humide", "Air humide · max", "% HR"],
  ["froid", "Froid · min", "°C"],
  ["chaud", "Chaud · max", "°C"],
] as const;

type CleSeuil = (typeof SEUILS)[number][0];

const GROUPES: Record<string, string> = {
  A: "tropicale tolérante",
  B: "tropicale de l'humidité",
  C: "succulente",
  D: "épiphyte",
  E: "sous-bois frais",
};

async function photoReduite(fichier: File): Promise<string> {
  const image = await createImageBitmap(fichier, { imageOrientation: "from-image" });
  const { largeur, hauteur } = dimensionsReduites(image.width, image.height);
  const toile = document.createElement("canvas");
  toile.width = largeur;
  toile.height = hauteur;
  const contexte = toile.getContext("2d");
  if (contexte === null) throw new Error("canvas");
  contexte.drawImage(image, 0, 0, largeur, hauteur);
  image.close();
  return toile.toDataURL("image/jpeg", 0.85);
}

function messagePhoto(e: unknown): string {
  if (e instanceof ApiError && e.status === 413) return "La photo est trop lourde. Prends-en une autre.";
  if (e instanceof ApiError && e.status === 503) {
    return "L'agent n'arrive pas à analyser la photo pour l'instant. Reprends une photo dans un moment.";
  }
  if (e instanceof TypeError) return "L'app ne répond pas. Vérifie ton accès tailnet, puis reprends une photo.";
  return "L'analyse n'a pas abouti. Reprends une photo.";
}

export function AjoutParPhoto({ inventaire }: { inventaire: Inventaire }) {
  const router = useRouter();
  const [apercu, setApercu] = useState<string | null>(null);
  const [analyse, setAnalyse] = useState<"attente" | "en_cours" | "erreur" | "faite">("attente");
  const [messageAnalyse, setMessageAnalyse] = useState<string | null>(null);
  const [resultat, setResultat] = useState<AnalysePhoto | null>(null);
  const [choix, setChoix] = useState<number | null>(null);
  const [piece, setPiece] = useState(() => pieceParDefaut(inventaire.pieces, inventaire.plants));
  const [nom, setNom] = useState("");
  const [seuils, setSeuils] = useState<Record<CleSeuil, string>>({ air_sec: "", air_humide: "", froid: "", chaud: "" });
  const [erreurs, setErreurs] = useState<ErreursPlante>({});
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const titreCandidats = useRef<HTMLHeadingElement>(null);
  const titrePlante = useRef<HTMLHeadingElement>(null);

  const nomsPris = useMemo(() => inventaire.plants.map((p) => p.nom), [inventaire]);
  const libellePiece = (id: string) => inventaire.pieces.find((p) => p.entity_id === id)?.label ?? id;
  const candidat: CandidatPhoto | null = resultat !== null && choix !== null ? (resultat.candidats[choix] ?? null) : null;
  const fiche = candidat?.fiche ?? null;

  // Focus follows the block that just unfolded (shape brief).
  useEffect(() => {
    if (analyse === "faite") titreCandidats.current?.focus();
  }, [analyse]);
  useEffect(() => {
    if (choix !== null) titrePlante.current?.focus();
  }, [choix]);

  async function photoChoisie(fichier: File | undefined) {
    if (fichier === undefined) return;
    setResultat(null);
    setChoix(null);
    setErreur(null);
    setMessageAnalyse(null);
    setAnalyse("en_cours");
    try {
      const donnees = await photoReduite(fichier);
      setApercu(donnees);
      const reponse = await apiPost<AnalysePhoto>("/inventory/photo-analysis", {
        image: donnees.slice(donnees.indexOf(",") + 1),
        mime: "image/jpeg",
      });
      setResultat(reponse);
      setAnalyse("faite");
    } catch (e) {
      setMessageAnalyse(e instanceof Error && e.message === "canvas" ? "Cette photo n'a pas pu être lue." : messagePhoto(e));
      setAnalyse("erreur");
    }
  }

  function choisir(index: number) {
    if (resultat === null) return;
    const retenu = resultat.candidats[index];
    setChoix(index);
    setErreurs({});
    setNom(nomSuggere(retenu.fiche?.nom_courant ?? retenu.nom_courant ?? retenu.espece, nomsPris, libellePiece(piece)));
  }

  async function enregistrer() {
    if (candidat === null || envoi) return;
    setErreur(null);
    const verifiees = validerPlante({ nom, seuils, humiditeCible: "" }, nomsPris);
    if (Object.keys(verifiees).length > 0) {
      setErreurs(verifiees);
      return;
    }
    const exigences: PlantInput["exigences"] = {};
    for (const [cle] of SEUILS) {
      const valeur = lireNombre(seuils[cle]).valeur;
      if (valeur !== undefined) exigences[cle] = valeur;
    }
    setEnvoi(true);
    try {
      const cree = await apiPost<{ id: string }>("/inventory/plants", {
        nom: nom.trim(),
        espece: fiche?.espece ?? candidat.espece,
        piece,
        exigences,
      } satisfies PlantInput);
      router.push(`/plante?id=${encodeURIComponent(cree.id)}&enregistre=ajoutee`);
    } catch (e) {
      const { champ, message } = erreurApi(e);
      if (champ !== undefined) setErreurs({ [champ]: message });
      else setErreur(message);
      setEnvoi(false);
    }
  }

  const reprendre = (
    <div className="photo-choix">
      <label className="bouton" htmlFor="photo-appareil">
        <Icone nom="photo_camera" taille={20} />
        {apercu === null ? "Prendre une photo" : "Reprendre une photo"}
      </label>
      <label className="bouton bouton--second" htmlFor="photo-galerie">
        <Icone nom="add" taille={20} />
        Choisir une photo
      </label>
    </div>
  );

  return (
    <form
      className="ajout"
      onSubmit={(e) => {
        e.preventDefault();
        void enregistrer();
      }}
    >
      <input
        id="photo-appareil"
        className="visuellement-cache"
        type="file"
        accept="image/*"
        capture="environment"
        onChange={(e) => {
          void photoChoisie(e.target.files?.[0]);
          e.target.value = ""; // the same photo picked again must re-run the analysis
        }}
      />
      <input
        id="photo-galerie"
        className="visuellement-cache"
        type="file"
        accept="image/*"
        onChange={(e) => {
          void photoChoisie(e.target.files?.[0]);
          e.target.value = ""; // the same photo picked again must re-run the analysis
        }}
      />

      <section className="carte" aria-labelledby="titre-photo">
        <div className="carte-tete">
          <Icone nom="photo_camera" taille={24} />
          <h2 id="titre-photo">Ta plante en photo</h2>
        </div>
        {apercu === null ? (
          <p className="texte-carte">
            Prends la plante de près, feuillage bien visible. L&apos;agent reconnaît l&apos;espèce et
            retrouve sa fiche dans ses sources.
          </p>
        ) : (
          // eslint-disable-next-line @next/next/no-img-element -- a local data URL, never served
          <img className="apercu-photo" src={apercu} alt="La photo de ta plante" />
        )}
        {analyse === "en_cours" ? (
          <p className="analyse-en-cours" role="status">
            <Icone nom="schedule" taille={18} />
            L&apos;agent observe la photo… cela peut prendre jusqu&apos;à une minute.
          </p>
        ) : (
          reprendre
        )}
        {analyse === "erreur" && messageAnalyse !== null && (
          <p className="erreur" role="alert">
            <Icone nom="warning" taille={18} />
            {messageAnalyse}
          </p>
        )}
      </section>

      {analyse === "faite" && resultat !== null && (
        <section className="carte apparait" aria-labelledby="titre-candidats">
          <div className="carte-tete">
            <Icone nom="eco" taille={24} />
            <h2 id="titre-candidats" ref={titreCandidats} tabIndex={-1}>
              {resultat.candidats.length === 0 ? "Aucune plante reconnue" : "C'est laquelle ?"}
            </h2>
          </div>
          {resultat.candidats.length === 0 ? (
            <p className="texte-carte">
              L&apos;agent ne reconnaît pas de plante sur cette photo. Reprends-la de plus près.
            </p>
          ) : (
            <div className="candidats" role="group" aria-labelledby="titre-candidats">
              {resultat.candidats.map((c, index) => (
                <button
                  type="button"
                  className="candidat"
                  aria-pressed={choix === index}
                  key={`${c.espece}-${index}`}
                  onClick={() => choisir(index)}
                >
                  <span className="candidat-nom">{c.fiche?.nom_courant ?? c.nom_courant ?? c.espece}</span>
                  <span className="espece">{c.fiche?.espece ?? c.espece}</span>
                  <span className="candidat-meta">
                    {[motConfiance(c.confiance), c.fiche !== null ? "fiche sourcée" : "pas encore documentée"]
                      .filter((x) => x !== null)
                      .join(" · ")}
                  </span>
                </button>
              ))}
            </div>
          )}
          <p className="aide" style={{ marginTop: 12 }}>
            Aucune ne correspond ? Reprends une photo, sous un autre angle.
          </p>
        </section>
      )}

      {candidat !== null && (
        <section className="carte apparait" aria-labelledby="titre-plante">
          <div className="carte-tete">
            <Icone nom="potted_plant" taille={24} />
            <h2 id="titre-plante" ref={titrePlante} tabIndex={-1}>
              Où vit-elle ?
            </h2>
          </div>
          <div className="champs">
            <div className="champ champ--large">
              <span className="etiquette" id="etiquette-piece">
                Pièce
              </span>
              <div className="puces-pieces" role="group" aria-labelledby="etiquette-piece">
                {inventaire.pieces.map((p) => (
                  <button
                    type="button"
                    className="puce"
                    aria-pressed={piece === p.entity_id}
                    key={p.entity_id}
                    onClick={() => setPiece(p.entity_id)}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>
            <div className="champ champ--large">
              <label className="etiquette" htmlFor="nom">
                Son nom
              </label>
              <input
                id="nom"
                value={nom}
                onChange={(e) => {
                  setNom(e.target.value);
                  setErreurs({});
                }}
                aria-invalid={erreurs.nom !== undefined || undefined}
                aria-describedby={erreurs.nom !== undefined ? "nom-erreur" : "nom-aide"}
              />
              {erreurs.nom !== undefined ? (
                <p className="erreur-champ" id="nom-erreur">
                  {erreurs.nom}
                </p>
              ) : (
                <p className="aide" id="nom-aide">
                  C&apos;est ce nom qui rattache tes Déclarations à la plante.
                </p>
              )}
            </div>
          </div>
        </section>
      )}

      {candidat !== null && fiche !== null && (
        <section className="carte apparait" aria-labelledby="titre-fiche">
          <div className="carte-tete">
            <Icone nom="check_circle" taille={24} />
            <h2 id="titre-fiche">Ce que l&apos;agent sait de l&apos;espèce</h2>
          </div>
          <dl className="resume-fiche">
            <div>
              <dt>Lumière</dt>
              <dd>{fiche.lumiere}</dd>
            </div>
            <div>
              <dt>Arrosage</dt>
              <dd>{fiche.arrosage}</dd>
            </div>
            <div>
              <dt>Saison</dt>
              <dd>{fiche.saisonnalite}</dd>
            </div>
            <div>
              <dt>Famille d&apos;arrosage</dt>
              <dd>
                {fiche.groupe} · {GROUPES[fiche.groupe] ?? ""}
              </dd>
            </div>
            <div>
              <dt>Seuils</dt>
              <dd className="mono">
                {SEUILS.filter(([cle]) => fiche.exigences[cle] !== undefined)
                  .map(([cle, libelle, unite]) => `${libelle} ${nombreFr(fiche.exigences[cle] as number)} ${unite}`)
                  .join(" · ") || "ceux de la pièce"}
              </dd>
            </div>
          </dl>
          <p className="sources-fiche">
            Sources :{" "}
            {fiche.sources.map((url, i) => (
              <span key={url}>
                {i > 0 && " · "}
                <a href={url} target="_blank" rel="noreferrer">
                  {hoteUrl(url)}
                </a>
              </span>
            ))}
          </p>
          <details className="ajuster">
            <summary>Ajuster les seuils pour cette plante</summary>
            <p className="aide">Laisse vide pour suivre la fiche, ou la pièce quand la fiche ne dit rien.</p>
            <div className="champs champs--4">
              {SEUILS.map(([cle, libelle, unite]) => (
                <div className="champ" key={cle}>
                  <label className="etiquette" htmlFor={`seuil-${cle}`}>
                    {libelle} ({unite})
                  </label>
                  <input
                    id={`seuil-${cle}`}
                    className="mono-champ"
                    inputMode="decimal"
                    value={seuils[cle]}
                    placeholder={fiche.exigences[cle] !== undefined ? `fiche : ${nombreFr(fiche.exigences[cle] as number)}` : "pièce"}
                    onChange={(e) => {
                      setSeuils({ ...seuils, [cle]: e.target.value });
                      setErreurs({});
                    }}
                    aria-invalid={erreurs[cle] !== undefined || undefined}
                    aria-describedby={erreurs[cle] !== undefined ? `seuil-${cle}-erreur` : undefined}
                  />
                  {erreurs[cle] !== undefined && (
                    <p className="erreur-champ" id={`seuil-${cle}-erreur`}>
                      {erreurs[cle]}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </details>
        </section>
      )}

      {candidat !== null && fiche === null && (
        <div className="bandeau apparait" role="status">
          <span className="rond">
            <Icone nom="info" taille={22} />
          </span>
          <p>
            <b>Espèce pas encore documentée.</b> L&apos;agent va rechercher sa fiche. En attendant, la
            plante est ajoutée comme ébauche : elle suit les seuils de sa pièce, sans conseil propre à
            l&apos;espèce.
          </p>
        </div>
      )}

      {erreur !== null && (
        <p className="erreur" role="alert">
          <Icone nom="warning" taille={18} />
          {erreur}
        </p>
      )}

      {candidat !== null && (
        <div className="pied-form">
          <Link href="/inventaire" className="bouton bouton--second">
            Annuler
          </Link>
          <button type="submit" className="bouton" disabled={nom.trim() === "" || envoi}>
            <Icone nom="check" taille={20} />
            {envoi ? "Enregistrement…" : fiche === null ? "Ajouter l'ébauche" : "Ajouter à l'Inventaire"}
          </button>
        </div>
      )}
    </form>
  );
}
