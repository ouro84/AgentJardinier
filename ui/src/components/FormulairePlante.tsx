// E4 - Formulaire plante (add / edit), Stitch "Formulaire plante": writes
// the Inventaire YAML in the volume (POST/PUT, validation + reload on the
// API side, grilling Q1). Autocomplete = species already in the Inventaire
// (grilling Q10); picking a tracked species takes over its settings
// (thresholds, group, descriptions). An empty threshold = inherit from the
// room (the placeholders show the room's resolution). The photo prefill
// (P8, issue #21) is announced on add only, disabled; the edit form keeps
// the full field set (impeccable critique 2026-11-29). Copy speaks "tu".

"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Icone } from "./Icone";
import { apiDelete, apiPost, apiPut } from "@/lib/api";
import { effacerBrouillon, ecrireBrouillon, lireBrouillon, stockageSession } from "@/lib/brouillon";
import { nombreFr } from "@/lib/format";
import { MATIERES_POT_CHOICES } from "@/lib/mots";
import type { Inventaire, Plante, PlantInput } from "@/lib/types";
import { erreurApi, lireNombre, validerPlante, type ChampPlante, type ErreursPlante } from "@/lib/validation";

export const ID_FORMULAIRE = "formulaire-plante";

const SEUILS = [
  ["air_sec", "Air sec · min (% HR)"] as const,
  ["air_humide", "Air humide · max (% HR)"] as const,
  ["froid", "Froid · min (°C)"] as const,
  ["chaud", "Chaud · max (°C)"] as const,
];

const ID_CHAMP: Record<ChampPlante, string> = {
  nom: "nom",
  air_sec: "seuil-air_sec",
  air_humide: "seuil-air_humide",
  froid: "seuil-froid",
  chaud: "seuil-chaud",
  humidite_cible: "humidite-cible",
};

const ORDRE_CHAMPS: ChampPlante[] = ["nom", "air_sec", "air_humide", "froid", "chaud", "humidite_cible"];

function MessageChamp({ champ, erreurs }: { champ: ChampPlante; erreurs: ErreursPlante }) {
  const message = erreurs[champ];
  if (message === undefined) return null;
  return (
    <p className="erreur-champ" id={`${ID_CHAMP[champ]}-erreur`}>
      {message}
    </p>
  );
}

function attributsChamp(champ: ChampPlante, erreurs: ErreursPlante, aide?: string) {
  const enErreur = erreurs[champ] !== undefined;
  const decrit = [enErreur ? `${ID_CHAMP[champ]}-erreur` : null, aide ?? null].filter((x) => x !== null).join(" ");
  return {
    "aria-invalid": enErreur || undefined,
    "aria-describedby": decrit === "" ? undefined : decrit,
  };
}

export function FormulairePlante({
  inventaire,
  plante,
}: {
  inventaire: Inventaire;
  plante?: Plante | null;
}) {
  const router = useRouter();
  const courante = plante ?? null;
  const edition = courante !== null;

  // Add form only: the session draft, read once at mount. The form renders
  // client-side after the inventory fetch, so this never runs at prerender.
  const [brouillon] = useState(() =>
    edition ? null : lireBrouillon<Record<string, string | Record<string, string>>>(stockageSession()),
  );
  const txt = (cle: string): string => {
    const valeur = brouillon?.[cle];
    return typeof valeur === "string" ? valeur : "";
  };
  const pieceBrouillon = inventaire.pieces.some((p) => p.entity_id === txt("piece")) ? txt("piece") : "";

  const [nom, setNom] = useState(plante?.nom ?? txt("nom"));
  const [espece, setEspece] = useState(plante?.espece ?? txt("espece"));
  const [piece, setPiece] = useState(
    plante?.piece ?? (pieceBrouillon !== "" ? pieceBrouillon : (inventaire.pieces[0]?.entity_id ?? "")),
  );
  const [seuils, setSeuils] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      SEUILS.map(([cle]) => [
        cle,
        plante !== undefined && plante !== null
          ? plante.exigences[cle].source === "plante"
            ? String(plante.exigences[cle].valeur)
            : ""
          : typeof brouillon?.seuils === "object" && brouillon.seuils !== null
            ? ((brouillon.seuils as Record<string, string>)[cle] ?? "")
            : "",
      ]),
    ),
  );
  const [groupe, setGroupe] = useState(plante?.groupe ?? txt("groupe"));
  const [lumiere, setLumiere] = useState(plante?.lumiere ?? txt("lumiere"));
  const [arrosage, setArrosage] = useState(plante?.arrosage ?? txt("arrosage"));
  const [saisonnalite, setSaisonnalite] = useState(plante?.saisonnalite ?? txt("saisonnalite"));
  const [pot, setPot] = useState(plante?.pot ?? txt("pot"));
  const [note, setNote] = useState(plante?.note ?? txt("note"));
  const [emplacement, setEmplacement] = useState(plante?.emplacement ?? txt("emplacement"));
  const [potMatiere, setPotMatiere] = useState<string>(plante?.pot_matiere ?? txt("potMatiere"));
  const [dateAcquisition, setDateAcquisition] = useState(plante?.date_acquisition ?? txt("dateAcquisition"));
  const [substrat, setSubstrat] = useState(plante?.substrat ?? txt("substrat"));
  const [humiditeCible, setHumiditeCible] = useState(
    plante?.humidite_cible !== null && plante?.humidite_cible !== undefined
      ? String(plante.humidite_cible)
      : txt("humiditeCible"),
  );
  const [repris, setRepris] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [erreurs, setErreurs] = useState<ErreursPlante>({});
  const annulerRetrait = useRef<HTMLButtonElement>(null);
  const [envoi, setEnvoi] = useState(false);
  const [confirmeSuppression, setConfirmeSuppression] = useState(false);

  const [brouillonRepris, setBrouillonRepris] = useState(brouillon !== null);

  useEffect(() => {
    if (edition) return;
    ecrireBrouillon(stockageSession(), {
      nom,
      espece,
      seuils,
      groupe,
      lumiere,
      arrosage,
      saisonnalite,
      pot,
      note,
      emplacement,
      potMatiere,
      dateAcquisition,
      substrat,
      humiditeCible,
      // The room alone is not a draft: it always has a default.
      ...(nom.trim() !== "" || espece.trim() !== "" ? { piece } : {}),
    });
  }, [
    edition,
    nom,
    espece,
    piece,
    seuils,
    groupe,
    lumiere,
    arrosage,
    saisonnalite,
    pot,
    note,
    emplacement,
    potMatiere,
    dateAcquisition,
    substrat,
    humiditeCible,
  ]);

  function oublierBrouillon() {
    effacerBrouillon(stockageSession());
    setBrouillonRepris(false);
  }

  function repartirDeZero() {
    oublierBrouillon();
    setNom("");
    setEspece("");
    setPiece(inventaire.pieces[0]?.entity_id ?? "");
    setSeuils(Object.fromEntries(SEUILS.map(([cle]) => [cle, ""])));
    setGroupe("");
    setLumiere("");
    setArrosage("");
    setSaisonnalite("");
    setPot("");
    setNote("");
    setEmplacement("");
    setPotMatiere("");
    setDateAcquisition("");
    setSubstrat("");
    setHumiditeCible("");
    setErreurs({});
    setRepris(null);
  }

  const especesConnues = useMemo(
    () => Array.from(new Set(inventaire.plants.map((p) => p.espece))).sort((a, b) => a.localeCompare(b)),
    [inventaire],
  );

  const seuilsPiece = useMemo(
    () => inventaire.pieces.find((p) => p.entity_id === piece)?.seuils ?? null,
    [inventaire, piece],
  );

  const autresNoms = useMemo(
    () => inventaire.plants.filter((p) => p.id !== courante?.id).map((p) => p.nom),
    [inventaire, courante],
  );

  useEffect(() => {
    if (!confirmeSuppression) return;
    annulerRetrait.current?.focus();
    function echap(e: KeyboardEvent) {
      if (e.key === "Escape") setConfirmeSuppression(false);
    }
    window.addEventListener("keydown", echap);
    return () => window.removeEventListener("keydown", echap);
  }, [confirmeSuppression]);

  function corrige(champ: ChampPlante) {
    if (erreurs[champ] === undefined) return;
    const reste = { ...erreurs };
    delete reste[champ];
    setErreurs(reste);
  }

  function signaler(nouvelles: ErreursPlante) {
    setErreurs(nouvelles);
    const premier = ORDRE_CHAMPS.find((champ) => nouvelles[champ] !== undefined);
    if (premier !== undefined) document.getElementById(ID_CHAMP[premier])?.focus();
  }

  function choisirEspeces(valeur: string) {
    setEspece(valeur);
    setRepris(null);
    if (edition) return;
    const modele = inventaire.plants.find((p) => p.espece.toLowerCase() === valeur.trim().toLowerCase());
    if (modele === undefined) return;
    setSeuils(
      Object.fromEntries(
        SEUILS.map(([cle]) => [cle, modele.exigences[cle].source === "plante" ? String(modele.exigences[cle].valeur) : ""]),
      ),
    );
    setGroupe(modele.groupe ?? "");
    setLumiere(modele.lumiere ?? "");
    setArrosage(modele.arrosage ?? "");
    setSaisonnalite(modele.saisonnalite ?? "");
    if (modele.humidite_cible !== null) setHumiditeCible(String(modele.humidite_cible));
    setRepris(
      `Réglages repris de « ${modele.nom} » (${modele.espece}), à relire.` +
        (modele.humidite_cible !== null ? " Humidité cible reprise aussi." : ""),
    );
  }

  async function envoyer() {
    if (envoi) return;
    setErreur(null);
    const verifiees = validerPlante(
      {
        nom,
        seuils: {
          air_sec: seuils.air_sec ?? "",
          air_humide: seuils.air_humide ?? "",
          froid: seuils.froid ?? "",
          chaud: seuils.chaud ?? "",
        },
        humiditeCible,
      },
      autresNoms,
    );
    if (Object.keys(verifiees).length > 0) {
      signaler(verifiees);
      return;
    }
    setErreurs({});
    setEnvoi(true);
    const exigences: PlantInput["exigences"] = {};
    for (const [cle] of SEUILS) {
      const valeur = lireNombre(seuils[cle] ?? "").valeur;
      if (valeur !== undefined) exigences[cle] = valeur;
    }
    const cible = lireNombre(humiditeCible).valeur;
    const corps: PlantInput = {
      nom: nom.trim(),
      espece: espece.trim(),
      piece,
      exigences,
      lumiere: lumiere.trim(),
      groupe: groupe.trim(),
      arrosage: arrosage.trim(),
      saisonnalite: saisonnalite.trim(),
      ...(pot.trim() === "" ? {} : { pot: pot.trim() }),
      ...(note.trim() === "" ? {} : { note: note.trim() }),
      ...(emplacement.trim() === "" ? {} : { emplacement: emplacement.trim() }),
      ...(potMatiere === "" ? {} : { pot_matiere: potMatiere as PlantInput["pot_matiere"] }),
      ...(dateAcquisition === "" ? {} : { date_acquisition: dateAcquisition }),
      ...(substrat.trim() === "" ? {} : { substrat: substrat.trim() }),
      ...(cible === undefined ? {} : { humidite_cible: cible }),
    };
    try {
      if (edition && courante !== null) {
        await apiPut(`/inventory/plants/${encodeURIComponent(courante.id)}`, corps);
        router.push(`/plante?id=${encodeURIComponent(courante.id)}&enregistre=modifiee`);
      } else {
        const cree = await apiPost<{ id: string }>("/inventory/plants", corps);
        effacerBrouillon(stockageSession());
        router.push(`/plante?id=${encodeURIComponent(cree.id)}&enregistre=ajoutee`);
      }
    } catch (e) {
      const { champ, message } = erreurApi(e);
      if (champ !== undefined) signaler({ [champ]: message });
      else setErreur(message);
      setEnvoi(false);
    }
  }

  async function supprimer() {
    if (courante === null) return;
    setEnvoi(true);
    setErreur(null);
    try {
      await apiDelete(`/inventory/plants/${encodeURIComponent(courante.id)}`);
      router.push("/inventaire");
    } catch (e) {
      setErreur(erreurApi(e).message);
      setEnvoi(false);
      setConfirmeSuppression(false);
    }
  }

  const annuler = courante !== null ? `/plante?id=${encodeURIComponent(courante.id)}` : "/inventaire";

  return (
    <div className={`grille-form${edition ? " grille-form--seule" : ""}`}>
      {!edition && (
        <div>
          <section className="carte ordre-2" aria-labelledby="titre-photo">
            <div className="carte-tete">
              <Icone nom="photo_camera" taille={24} />
              <h2 id="titre-photo">Ajouter par photo</h2>
            </div>
            <p className="texte-carte" style={{ marginBottom: 14 }}>
              Bientôt, une photo suffira : l&apos;agent reconnaîtra l&apos;espèce et remplira sa fiche
              à partir de ses sources. En attendant, remplis le formulaire.
            </p>
            <div className="photo-m4" aria-disabled="true">
              <span className="rond">
                <Icone nom="photo_camera" taille={28} />
              </span>
              <b>Pas encore disponible</b>
            </div>
          </section>
        </div>
      )}

      <div>
        <form
          id={ID_FORMULAIRE}
          className="carte formulaire ordre-1"
          onSubmit={(e) => {
            e.preventDefault();
            void envoyer();
          }}
        >
          {brouillonRepris && (
            <p className="reprise" role="status">
              Brouillon repris là où tu l&apos;avais laissé.{" "}
              <button
                type="button"
                className="lien-texte"
                onClick={repartirDeZero}
              >
                Repartir de zéro
              </button>
            </p>
          )}
          <section className="form-section" aria-labelledby="titre-identite">
            <h2 id="titre-identite">Identité & emplacement</h2>
            <p className="chapeau">Ce que l&apos;Inventaire sait de la plante et où elle vit.</p>
            <div className="champs">
              <div className="champ">
                <label className="etiquette" htmlFor="nom">
                  Nom d&apos;usage
                </label>
                <input
                  id="nom"
                  value={nom}
                  onChange={(e) => {
                    setNom(e.target.value);
                    corrige("nom");
                  }}
                  placeholder="Ex. : Grand Pothos"
                  aria-required="true"
                  {...attributsChamp("nom", erreurs)}
                />
                <MessageChamp champ="nom" erreurs={erreurs} />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="espece">
                  Espèce (nom latin)
                </label>
                <input
                  id="espece"
                  className="italique"
                  value={espece}
                  onChange={(e) => choisirEspeces(e.target.value)}
                  list="especes-suivies"
                  placeholder="Ex. : Epipremnum aureum"
                  required
                />
                <datalist id="especes-suivies">
                  {especesConnues.map((esp) => (
                    <option value={esp} key={esp} />
                  ))}
                </datalist>
              </div>
              {repris !== null && (
                <p className="reprise champ--large" role="status">
                  {repris}
                </p>
              )}
              <div className="champ">
                <label className="etiquette" htmlFor="piece">
                  Pièce
                </label>
                <select id="piece" value={piece} onChange={(e) => setPiece(e.target.value)}>
                  {inventaire.pieces.map((p) => (
                    <option value={p.entity_id} key={p.entity_id}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="emplacement">
                  Emplacement (facultatif)
                </label>
                <input
                  id="emplacement"
                  value={emplacement}
                  onChange={(e) => setEmplacement(e.target.value)}
                  placeholder="Ex. : près de la fenêtre est"
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="pot-matiere">
                  Matière du pot (facultatif)
                </label>
                <select id="pot-matiere" value={potMatiere} onChange={(e) => setPotMatiere(e.target.value)}>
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
                  Pot (facultatif)
                </label>
                <input id="pot" value={pot} onChange={(e) => setPot(e.target.value)} placeholder="Ex. : 24 cm" />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="substrat">
                  Substrat (facultatif)
                </label>
                <input
                  id="substrat"
                  value={substrat}
                  onChange={(e) => setSubstrat(e.target.value)}
                  placeholder="Ex. : terreau + billes d'argile"
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="date-acquisition">
                  Acquise le (facultatif)
                </label>
                <input
                  id="date-acquisition"
                  type="date"
                  value={dateAcquisition}
                  onChange={(e) => setDateAcquisition(e.target.value)}
                />
              </div>
            </div>
          </section>

          <section className="form-section" aria-labelledby="titre-seuils">
            <h2 id="titre-seuils">Seuils & exigences</h2>
            <p className="chapeau">
              Au-delà de ces limites, la plante passe en État (air sec, froid…). Laisse un champ vide
              pour suivre la pièce.
            </p>
            <div className="champs champs--4">
              {SEUILS.map(([cle, libelle]) => (
                <div className="champ" key={cle}>
                  <label className="etiquette" htmlFor={`seuil-${cle}`}>
                    {libelle}
                  </label>
                  <input
                    id={`seuil-${cle}`}
                    className="mono-champ"
                    value={seuils[cle] ?? ""}
                    onChange={(e) => {
                      setSeuils({ ...seuils, [cle]: e.target.value });
                      corrige(cle);
                    }}
                    inputMode="decimal"
                    placeholder={seuilsPiece !== null ? `hérité : ${nombreFr(seuilsPiece[cle])}` : "hérité"}
                    {...attributsChamp(cle, erreurs)}
                  />
                  <MessageChamp champ={cle} erreurs={erreurs} />
                </div>
              ))}
            </div>
            <div className="champs" style={{ marginTop: 16 }}>
              <div className="champ">
                <label className="etiquette" htmlFor="humidite-cible">
                  Humidité cible (facultatif)
                </label>
                <input
                  id="humidite-cible"
                  className="mono-champ"
                  value={humiditeCible}
                  onChange={(e) => {
                    setHumiditeCible(e.target.value);
                    corrige("humidite_cible");
                  }}
                  inputMode="decimal"
                  placeholder="Ex. : 65"
                  {...attributsChamp("humidite_cible", erreurs, "humidite-cible-aide")}
                />
                <MessageChamp champ="humidite_cible" erreurs={erreurs} />
                <p className="aide" id="humidite-cible-aide">Simple repère pour les Conseils : seul le seuil Air sec déclenche un État.</p>
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="groupe">
                  Groupe d&apos;arrosage
                </label>
                <select id="groupe" value={groupe} onChange={(e) => setGroupe(e.target.value)}>
                  <option value="">Celui de la fiche de l&apos;espèce</option>
                  <option value="A">A · tropicale tolérante : sec sur 2-3 cm, puis à fond</option>
                  <option value="B">B · tropicale de l&apos;humidité : frais, jamais détrempé</option>
                  <option value="C">C · succulente : sec complet entre deux arrosages</option>
                  <option value="D">D · épiphyte : substrat aéré, environ une fois par semaine</option>
                  <option value="E">E · sous-bois frais : sec sur 1-2 cm</option>
                </select>
                <p className="aide">Fixe le rythme d&apos;arrosage du calendrier, selon la saison.</p>
              </div>
            </div>
          </section>

          <section className="form-section" aria-labelledby="titre-entretien">
            <h2 id="titre-entretien">Entretien</h2>
            <p className="chapeau">
              Ce que l&apos;agent relit pour formuler ses Conseils. Laisse vide pour suivre la fiche de
              l&apos;espèce.
            </p>
            <div className="champs">
              <div className="champ champ--large">
                <label className="etiquette" htmlFor="lumiere">
                  Lumière
                </label>
                <input
                  id="lumiere"
                  value={lumiere}
                  onChange={(e) => setLumiere(e.target.value)}
                  placeholder="Ex. : moyenne, faible tolérée longtemps"
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="arrosage">
                  Arrosage
                </label>
                <textarea
                  id="arrosage"
                  value={arrosage}
                  onChange={(e) => setArrosage(e.target.value)}
                  placeholder="Ex. : quand le terreau est sec sur 2-3 cm, arroser à fond"
                />
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="saisonnalite">
                  Saisonnalité
                </label>
                <textarea
                  id="saisonnalite"
                  value={saisonnalite}
                  onChange={(e) => setSaisonnalite(e.target.value)}
                  placeholder="Ex. : repos de novembre à février, arrosage réduit"
                />
              </div>
              <div className="champ champ--large">
                <label className="etiquette" htmlFor="note">
                  Note (facultatif)
                </label>
                <input id="note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Toxicité, sève, etc." />
              </div>
            </div>
          </section>

          {erreur !== null && (
            <p className="erreur" role="alert">
              <Icone nom="warning" taille={18} />
              {erreur}
            </p>
          )}

          <div className="pied-form">
            {courante !== null && (
              <button
                type="button"
                className="bouton bouton--second"
                style={{ marginRight: "auto", color: "var(--rouge)" }}
                onClick={() => setConfirmeSuppression(true)}
              >
                Retirer de l&apos;Inventaire
              </button>
            )}
            <Link href={annuler} className="bouton bouton--second" onClick={() => edition || oublierBrouillon()}>
              Annuler
            </Link>
            <button type="submit" className="bouton" disabled={envoi}>
              <Icone nom="check" taille={20} />
              {envoi ? "Enregistrement…" : "Enregistrer dans l'Inventaire"}
            </button>
          </div>
        </form>
      </div>

      {confirmeSuppression && courante !== null && (
        <div className="voile">
          <div className="feuille" role="alertdialog" aria-modal="true" aria-labelledby="titre-retrait">
            <span className="poignee" aria-hidden="true" />
            <div className="feuille-tete">
              <div className="texte">
                <h2 id="titre-retrait">Retirer {courante.nom} ?</h2>
                <p>
                  La plante sort de l&apos;Inventaire. Son historique (Déclarations, Conseils) reste
                  intact.
                </p>
              </div>
            </div>
            <div className="feuille-pied">
              <button
                type="button"
                className="bouton bouton--second"
                ref={annulerRetrait}
                onClick={() => setConfirmeSuppression(false)}
              >
                Annuler
              </button>
              <button type="button" className="bouton bouton--danger" onClick={() => void supprimer()} disabled={envoi}>
                {envoi ? "Retrait…" : "Retirer"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
