// E4 - Ajouter une plante par photo (issue #21 PR C, shape brief validated
// 2026-11-29, ADR 0008; issue #103). One page that unfolds: photo -> up to
// three species; the room and the name show as soon as the photo is analysed
// (the name is suggested until typed over), with a "Plus de détails" block of
// optional fields -> the sourced Fiche espèce (read-only, with an "Ajuster"
// disclosure for the plant's own thresholds) -> save. No fiche: the plant is
// saved as an Ébauche. The photo is resized in the browser and never kept.
// If no candidate fits, the vision is down, or the plant is already known by
// name: the manual path ("Je connais son nom") types the species instead.
// Each candidate carries a reference photo of its species (#103) so two close
// Latin names can be told apart. The manual path searches species by common or
// Latin name (iNaturalist autocomplete, via the backend) and shows the same
// cards; if nothing fits or the search is down, the typed text is kept as is.

"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Icone } from "./Icone";
import { VignetteEspece } from "./VignetteEspece";
import { ApiError, apiFetch, apiPost } from "@/lib/api";
import {
  DETAILS_VIDES,
  EXTERIEUR_VIDES,
  detailsEnvoyes,
  exterieurEnvoyes,
  motConfiance,
  nomSuggere,
  pieceParDefaut,
  type DetailsPlante,
  type ExterieurPlante,
} from "@/lib/ajout";
import { hoteUrl, nombreFr } from "@/lib/format";
import { photoReduite } from "@/lib/photo";
import { MATIERES_POT_CHOICES } from "@/lib/mots";
import type { AnalysePhoto, CandidatPhoto, Inventaire, PlantInput } from "@/lib/types";
import { erreurApi, lireNombre, validerPlante, type ErreursPlante } from "@/lib/validation";

const SEUILS = [
  ["air_sec", "Air sec · min", "% HR"],
  ["air_humide", "Air humide · max", "% HR"],
  ["froid", "Froid · min", "°C"],
  ["chaud", "Chaud · max", "°C"],
] as const;

type CleSeuil = (typeof SEUILS)[number][0];

const CULTURES = [
  ["pot", "En pot"],
  ["pleine_terre", "En pleine terre"],
] as const;

const HIVERNAGES = [
  ["rentrer", "La rentrer"],
  ["proteger", "La protéger dehors"],
  ["dehors", "La laisser dehors"],
] as const;

const GROUPES: Record<string, string> = {
  A: "tropicale tolérante",
  B: "tropicale de l'humidité",
  C: "succulente",
  D: "épiphyte",
  E: "sous-bois frais",
};

const DELAI_RECHERCHE_MS = 400;

function BoutonCandidat({
  candidat: c,
  choisi,
  onChoisir,
}: {
  candidat: CandidatPhoto;
  choisi: boolean;
  onChoisir: () => void;
}) {
  return (
    <button type="button" className="candidat" aria-pressed={choisi} onClick={onChoisir}>
      <VignetteEspece espece={c.fiche?.espece ?? c.espece} image={c.image ?? null} />
      <span className="candidat-texte">
        <span className="candidat-nom">{c.fiche?.nom_courant ?? c.nom_courant ?? c.espece}</span>
        <span className="espece">{c.fiche?.espece ?? c.espece}</span>
        <span className="candidat-meta">
          {[motConfiance(c.confiance), c.fiche !== null ? "fiche sourcée" : "pas encore documentée"]
            .filter((x) => x !== null)
            .join(" · ")}
        </span>
      </span>
    </button>
  );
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
  // The typed name, or null while the suggestion (from the chosen candidate) stands.
  const [nomSaisi, setNomSaisi] = useState<string | null>(null);
  const [manuel, setManuel] = useState(false);
  // Manual path: the typed text, what the search found, and which one was picked.
  const [recherche, setRecherche] = useState("");
  const [propositions, setPropositions] = useState<CandidatPhoto[]>([]);
  const [choixManuel, setChoixManuel] = useState<number | null>(null);
  const [etatRecherche, setEtatRecherche] = useState<"repos" | "en_cours" | "vide" | "erreur">("repos");
  const minuterie = useRef<ReturnType<typeof setTimeout> | null>(null);
  const derniereRecherche = useRef(0);
  const [details, setDetails] = useState<DetailsPlante>(DETAILS_VIDES);
  const [exterieur, setExterieur] = useState<ExterieurPlante>(EXTERIEUR_VIDES);
  const [seuils, setSeuils] = useState<Record<CleSeuil, string>>({ air_sec: "", air_humide: "", froid: "", chaud: "" });
  const [erreurs, setErreurs] = useState<ErreursPlante>({});
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const titreCandidats = useRef<HTMLHeadingElement>(null);
  const titrePlante = useRef<HTMLHeadingElement>(null);
  const champEspece = useRef<HTMLInputElement>(null);
  const champZone = useRef<HTMLSelectElement>(null);

  const nomsPris = useMemo(() => inventaire.plants.map((p) => p.nom), [inventaire]);
  const especesConnues = useMemo(
    () => Array.from(new Set(inventaire.plants.map((p) => p.espece))).sort((a, b) => a.localeCompare(b)),
    [inventaire],
  );
  const libellePiece = (id: string) => inventaire.pieces.find((p) => p.entity_id === id)?.label ?? id;
  const pieceChoisie = inventaire.pieces.find((p) => p.entity_id === piece) ?? null;
  const dehors = pieceChoisie?.exterieure === true;
  const piecesInterieures = inventaire.pieces.filter((p) => !p.exterieure);
  const candidat: CandidatPhoto | null = manuel
    ? choixManuel !== null
      ? (propositions[choixManuel] ?? null)
      : null
    : resultat !== null && choix !== null
      ? (resultat.candidats[choix] ?? null)
      : null;
  const fiche = candidat?.fiche ?? null;
  // On the manual path, no card picked = the typed text as is.
  const especeFinale = candidat !== null ? (fiche?.espece ?? candidat.espece) : manuel ? recherche.trim() : "";
  const suggestion =
    candidat === null
      ? ""
      : nomSuggere(fiche?.nom_courant ?? candidat.nom_courant ?? candidat.espece, nomsPris, libellePiece(piece));
  const nom = nomSaisi ?? suggestion;
  // The room and the name come as soon as the photo is analysed, or on the manual path.
  const detailsVisibles = manuel || analyse === "faite";

  // Focus follows the block that just unfolded (shape brief).
  useEffect(() => {
    if (analyse === "faite") titreCandidats.current?.focus();
  }, [analyse]);
  useEffect(() => {
    if (choix !== null) titrePlante.current?.focus();
  }, [choix]);
  useEffect(() => {
    if (manuel) champEspece.current?.focus();
  }, [manuel]);
  useEffect(() => {
    if (erreurs.zone !== undefined) champZone.current?.focus();
  }, [erreurs.zone]);
  useEffect(
    () => () => {
      if (minuterie.current !== null) clearTimeout(minuterie.current);
    },
    [],
  );

  async function photoChoisie(fichier: File | undefined) {
    if (fichier === undefined) return;
    setManuel(false);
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
    setChoix(index);
    setErreurs({});
  }

  function changerPiece(id: string) {
    setPiece(id);
    setErreurs({});
    const cible = inventaire.pieces.find((p) => p.entity_id === id);
    if (cible?.exterieure !== true || !cible.zones.some((z) => z.id === exterieur.zone)) {
      setExterieur({ ...exterieur, zone: "" });
    }
  }

  function arreterRecherche() {
    if (minuterie.current !== null) clearTimeout(minuterie.current);
    minuterie.current = null;
    derniereRecherche.current += 1; // an answer still on its way is now stale
  }

  async function chercher(texte: string, numero: number) {
    try {
      const reponse = await apiFetch<{ candidats: CandidatPhoto[] }>(
        `/inventory/species-search?q=${encodeURIComponent(texte)}`,
      );
      if (numero !== derniereRecherche.current) return;
      setPropositions(reponse.candidats);
      setEtatRecherche(reponse.candidats.length === 0 ? "vide" : "repos");
    } catch {
      if (numero !== derniereRecherche.current) return;
      setPropositions([]);
      setEtatRecherche("erreur");
    }
  }

  function saisirRecherche(texte: string) {
    setRecherche(texte);
    setChoixManuel(null);
    setErreurs({});
    arreterRecherche();
    if (texte.trim().length < 2) {
      setPropositions([]);
      setEtatRecherche("repos");
      return;
    }
    setEtatRecherche("en_cours");
    const numero = derniereRecherche.current;
    minuterie.current = setTimeout(() => void chercher(texte.trim(), numero), DELAI_RECHERCHE_MS);
  }

  function saisirLeNom() {
    setManuel(true);
    setErreur(null);
    setErreurs({});
  }

  async function enregistrer() {
    if (especeFinale === "" || envoi) return;
    setErreur(null);
    const verifiees = validerPlante({ nom, seuils, humiditeCible: "", exterieure: dehors, zone: exterieur.zone }, nomsPris);
    if (Object.keys(verifiees).length > 0) {
      setErreurs(verifiees);
      return;
    }
    // The thresholds are only editable next to a fiche: nothing typed there counts without one.
    const exigences: PlantInput["exigences"] = {};
    if (fiche !== null) {
      for (const [cle] of SEUILS) {
        const valeur = lireNombre(seuils[cle]).valeur;
        if (valeur !== undefined) exigences[cle] = valeur;
      }
    }
    setEnvoi(true);
    try {
      const cree = await apiPost<{ id: string }>("/inventory/plants", {
        nom: nom.trim(),
        espece: especeFinale,
        piece,
        exigences,
        ...detailsEnvoyes(details),
        ...exterieurEnvoyes(exterieur, dehors),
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
      {!manuel && (
        <button type="button" className="lien-action" onClick={saisirLeNom}>
          <Icone nom="edit" taille={18} />
          Sans photo : je connais son nom
        </button>
      )}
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
        {analyse === "erreur" && !manuel && (
          <button type="button" className="lien-action" onClick={saisirLeNom}>
            <Icone nom="edit" taille={18} />
            Ou saisis son nom, si tu le connais
          </button>
        )}
      </section>

      {manuel && (
        <section className="carte apparait" aria-labelledby="titre-espece">
          <div className="carte-tete">
            <Icone nom="eco" taille={24} />
            <h2 id="titre-espece">Quelle plante ?</h2>
          </div>
          <div className="champ">
            <label className="etiquette" htmlFor="espece">
              Son nom, courant ou latin
            </label>
            <input
              id="espece"
              ref={champEspece}
              value={recherche}
              onChange={(e) => saisirRecherche(e.target.value)}
              list="especes-suivies"
              autoComplete="off"
              placeholder="Ex. : arum, pothos, Epipremnum aureum"
              aria-describedby="espece-aide"
            />
            <datalist id="especes-suivies">
              {especesConnues.map((esp) => (
                <option value={esp} key={esp} />
              ))}
            </datalist>
            <p className="aide" id="espece-aide">
              Tape un nom : l&apos;agent propose des plantes avec leur photo. Si l&apos;agent connaît l&apos;espèce, il
              rattache sa fiche ; sinon la plante est ajoutée comme ébauche.
            </p>
          </div>
          {etatRecherche === "en_cours" && (
            <p className="analyse-en-cours" role="status">
              <Icone nom="schedule" taille={18} />
              Recherche…
            </p>
          )}
          {propositions.length > 0 && (
            <div className="candidats" role="group" aria-label="Plantes trouvées" style={{ marginTop: 14 }}>
              {propositions.map((c, index) => (
                <BoutonCandidat
                  candidat={c}
                  choisi={choixManuel === index}
                  key={`${c.espece}-${index}`}
                  onChoisir={() => {
                    setChoixManuel(index);
                    setErreurs({});
                  }}
                />
              ))}
            </div>
          )}
          {etatRecherche === "vide" && (
            <p className="aide" style={{ marginTop: 12 }}>
              Rien de trouvé. Le texte saisi sera gardé tel quel.
            </p>
          )}
          {etatRecherche === "erreur" && (
            <p className="aide" style={{ marginTop: 12 }}>
              La recherche ne répond pas pour l&apos;instant. Le texte saisi sera gardé tel quel : un nom latin est le
              plus sûr.
            </p>
          )}
        </section>
      )}

      {!manuel && analyse === "faite" && resultat !== null && (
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
                <BoutonCandidat
                  candidat={c}
                  choisi={choix === index}
                  key={`${c.espece}-${index}`}
                  onChoisir={() => choisir(index)}
                />
              ))}
            </div>
          )}
          <p className="aide" style={{ marginTop: 12 }}>
            Aucune ne correspond ? Reprends une photo, sous un autre angle.
          </p>
          <button type="button" className="lien-action" onClick={saisirLeNom}>
            <Icone nom="edit" taille={18} />
            Je connais son nom
          </button>
        </section>
      )}

      {detailsVisibles && (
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
                    onClick={() => changerPiece(p.entity_id)}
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
                placeholder="Ex. : Pothos du salon"
                onChange={(e) => {
                  setNomSaisi(e.target.value);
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
            {dehors && (
              <>
                <div className="champ">
                  <label className="etiquette" htmlFor="zone">
                    Zone
                  </label>
                  <select
                    id="zone"
                    ref={champZone}
                    value={exterieur.zone}
                    onChange={(e) => {
                      setExterieur({ ...exterieur, zone: e.target.value });
                      setErreurs({});
                    }}
                    aria-invalid={erreurs.zone !== undefined || undefined}
                    aria-describedby={erreurs.zone !== undefined ? "zone-erreur" : undefined}
                  >
                    <option value="">Choisis une zone</option>
                    {(pieceChoisie?.zones ?? []).map((z) => (
                      <option value={z.id} key={z.id}>
                        {z.label}
                      </option>
                    ))}
                  </select>
                  {erreurs.zone !== undefined && (
                    <p className="erreur-champ" id="zone-erreur">
                      {erreurs.zone}
                    </p>
                  )}
                </div>
                <div className="champ">
                  <label className="etiquette" htmlFor="mode">
                    Culture
                  </label>
                  <select
                    id="mode"
                    value={exterieur.mode}
                    onChange={(e) => setExterieur({ ...exterieur, mode: e.target.value })}
                  >
                    <option value="">Non renseignée</option>
                    {CULTURES.map(([valeur, libelle]) => (
                      <option value={valeur} key={valeur}>
                        {libelle}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="champ">
                  <label className="etiquette" htmlFor="hivernage">
                    Hivernage
                  </label>
                  <select
                    id="hivernage"
                    value={exterieur.hivernage}
                    onChange={(e) => setExterieur({ ...exterieur, hivernage: e.target.value })}
                  >
                    <option value="">Non renseigné</option>
                    {HIVERNAGES.map(([valeur, libelle]) => (
                      <option value={valeur} key={valeur}>
                        {libelle}
                      </option>
                    ))}
                  </select>
                </div>
                {exterieur.hivernage === "rentrer" && (
                  <div className="champ">
                    <label className="etiquette" htmlFor="piece-hiver">
                      Pièce d&apos;hiver
                    </label>
                    <select
                      id="piece-hiver"
                      value={exterieur.pieceHiver}
                      onChange={(e) => setExterieur({ ...exterieur, pieceHiver: e.target.value })}
                      required
                    >
                      <option value="">Choisis une pièce</option>
                      {piecesInterieures.map((p) => (
                        <option value={p.entity_id} key={p.entity_id}>
                          {p.label}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </>
            )}
          </div>
          <details className="ajuster">
            <summary>Plus de détails</summary>
            <p className="aide">Tout est facultatif : tu pourras compléter plus tard depuis la fiche de la plante.</p>
            <div className="champs">
              <div className="champ">
                <label className="etiquette" htmlFor="emplacement">
                  Emplacement
                </label>
                <input
                  id="emplacement"
                  value={details.emplacement}
                  onChange={(e) => setDetails({ ...details, emplacement: e.target.value })}
                  placeholder="Ex. : près de la fenêtre est"
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="pot-matiere">
                  Matière du pot
                </label>
                <select
                  id="pot-matiere"
                  value={details.potMatiere}
                  onChange={(e) => setDetails({ ...details, potMatiere: e.target.value })}
                >
                  <option value="">Non renseignée</option>
                  {MATIERES_POT_CHOICES.map((m) => (
                    <option value={m.valeur} key={m.valeur}>
                      {m.libelle}
                    </option>
                  ))}
                </select>
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="pot">
                  Pot
                </label>
                <input
                  id="pot"
                  value={details.pot}
                  onChange={(e) => setDetails({ ...details, pot: e.target.value })}
                  placeholder="Ex. : 24 cm"
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="substrat">
                  Substrat
                </label>
                <input
                  id="substrat"
                  value={details.substrat}
                  onChange={(e) => setDetails({ ...details, substrat: e.target.value })}
                  placeholder="Ex. : terreau + billes d'argile"
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="date-acquisition">
                  Acquise le
                </label>
                <input
                  id="date-acquisition"
                  type="date"
                  value={details.dateAcquisition}
                  onChange={(e) => setDetails({ ...details, dateAcquisition: e.target.value })}
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="note">
                  Note
                </label>
                <input
                  id="note"
                  value={details.note}
                  onChange={(e) => setDetails({ ...details, note: e.target.value })}
                  placeholder="Toxicité, sève, etc."
                />
              </div>
            </div>
          </details>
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

      {manuel && candidat === null && especeFinale !== "" && (
        <div className="bandeau apparait" role="status">
          <span className="rond">
            <Icone nom="info" taille={22} />
          </span>
          <p>
            <b>Fiche de l&apos;espèce.</b> Si l&apos;agent la connaît déjà, elle est rattachée à la plante. Sinon la
            plante est ajoutée comme ébauche : elle suit les seuils de sa pièce, sans conseil propre à l&apos;espèce,
            le temps que l&apos;agent rédige la fiche.
          </p>
        </div>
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

      {detailsVisibles && (
        <div className="pied-form">
          {especeFinale === "" && (
            <p className="aide" style={{ marginRight: "auto" }}>
              {manuel ? "Indique l'espèce pour ajouter la plante." : "Choisis une espèce pour ajouter la plante."}
            </p>
          )}
          <Link href="/inventaire" className="bouton bouton--second">
            Annuler
          </Link>
          <button type="submit" className="bouton" disabled={nom.trim() === "" || especeFinale === "" || envoi}>
            <Icone nom="check" taille={20} />
            {envoi ? "Enregistrement…" : candidat !== null && fiche === null ? "Ajouter l'ébauche" : "Ajouter à l'Inventaire"}
          </button>
        </div>
      )}
    </form>
  );
}
