// E4 - Modifier une plante (edit only since #21 PR C: adding goes through
// AjoutParPhoto). Writes the Inventaire YAML in the volume (PUT, validation
// + reload on the API side). ADR 0008: the fields show the effective values
// (plant override > Fiche espèce); the API keeps only what differs from the
// fiche, so an emptied field goes back to the fiche, an empty threshold to
// the fiche or the room. Copy speaks "tu".

"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Icone } from "./Icone";
import { apiDelete, apiPut } from "@/lib/api";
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
  zone: "zone",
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

export function FormulairePlante({ inventaire, plante }: { inventaire: Inventaire; plante: Plante }) {
  const router = useRouter();


  const [nom, setNom] = useState(plante.nom);
  const [espece, setEspece] = useState(plante.espece);
  const [piece, setPiece] = useState(plante.piece);
  // Only the plant's own thresholds are typed values; the fiche's and the
  // room's show as placeholders (ADR 0008).
  const [seuils, setSeuils] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      SEUILS.map(([cle]) => [
        cle,
        plante.exigences[cle].source === "plante" ? String(plante.exigences[cle].valeur) : "",
      ]),
    ),
  );
  const [groupe, setGroupe] = useState(plante.groupe ?? "");
  const [lumiere, setLumiere] = useState(plante.lumiere ?? "");
  const [arrosage, setArrosage] = useState(plante.arrosage ?? "");
  const [saisonnalite, setSaisonnalite] = useState(plante.saisonnalite ?? "");
  const [pot, setPot] = useState(plante.pot ?? "");
  const [note, setNote] = useState(plante.note ?? "");
  const [emplacement, setEmplacement] = useState(plante.emplacement ?? "");
  const [potMatiere, setPotMatiere] = useState<string>(plante.pot_matiere ?? "");
  const [dateAcquisition, setDateAcquisition] = useState(plante.date_acquisition ?? "");
  const [substrat, setSubstrat] = useState(plante.substrat ?? "");
  const [humiditeCible, setHumiditeCible] = useState(
    plante.humidite_cible !== null ? String(plante.humidite_cible) : "",
  );
  // M6 (ADR 0014): what an outdoor plant adds to the Inventaire. They survive
  // a winter indoors, so they are kept whatever the room.
  const [zone, setZone] = useState(plante.zone ?? "");
  const [mode, setMode] = useState<string>(plante.mode ?? "");
  const [hivernage, setHivernage] = useState<string>(plante.hivernage ?? "");
  const [pieceHiver, setPieceHiver] = useState(plante.piece_hiver ?? "");
  const [arrosageExterieur, setArrosageExterieur] = useState(plante.arrosage_exterieur ?? "");
  const [fragileVent, setFragileVent] = useState(plante.fragile_vent);
  const [erreur, setErreur] = useState<string | null>(null);
  const [erreurs, setErreurs] = useState<ErreursPlante>({});
  const annulerRetrait = useRef<HTMLButtonElement>(null);
  const [envoi, setEnvoi] = useState(false);
  const [confirmeSuppression, setConfirmeSuppression] = useState(false);


  const especesConnues = useMemo(
    () => Array.from(new Set(inventaire.plants.map((p) => p.espece))).sort((a, b) => a.localeCompare(b)),
    [inventaire],
  );

  const seuilsPiece = useMemo(
    () => inventaire.pieces.find((p) => p.entity_id === piece)?.seuils ?? null,
    [inventaire, piece],
  );

  const pieceChoisie = inventaire.pieces.find((p) => p.entity_id === piece) ?? null;
  const dehors = pieceChoisie?.exterieure === true;
  const piecesInterieures = inventaire.pieces.filter((p) => !p.exterieure);
  // The outdoor block shows for an outdoor room, or for a plant that has
  // already been outdoors (a plant brought in for the winter).
  const montreExterieur = dehors || plante.mode !== null || plante.hivernage !== null;

  function changerPiece(id: string) {
    setPiece(id);
    const cible = inventaire.pieces.find((p) => p.entity_id === id);
    if (cible?.exterieure === true) {
      if (!cible.zones.some((z) => z.id === zone)) setZone(cible.zones[0]?.id ?? "");
    } else {
      setZone("");
    }
  }

  const autresNoms = useMemo(
    () => inventaire.plants.filter((p) => p.id !== plante.id).map((p) => p.nom),
    [inventaire, plante],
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
      ...(dehors && zone !== "" ? { zone } : {}),
      ...(mode === "" ? {} : { mode: mode as PlantInput["mode"] }),
      ...(hivernage === "" ? {} : { hivernage: hivernage as PlantInput["hivernage"] }),
      ...(hivernage === "rentrer" && pieceHiver !== "" ? { piece_hiver: pieceHiver } : {}),
      ...(arrosageExterieur.trim() === "" ? {} : { arrosage_exterieur: arrosageExterieur.trim() }),
      fragile_vent: fragileVent,
    };
    try {
      await apiPut(`/inventory/plants/${encodeURIComponent(plante.id)}`, corps);
      router.push(`/plante?id=${encodeURIComponent(plante.id)}&enregistre=modifiee`);
    } catch (e) {
      const { champ, message } = erreurApi(e);
      if (champ !== undefined) signaler({ [champ]: message });
      else setErreur(message);
      setEnvoi(false);
    }
  }

  async function supprimer() {
    setEnvoi(true);
    setErreur(null);
    try {
      await apiDelete(`/inventory/plants/${encodeURIComponent(plante.id)}`);
      router.push("/inventaire");
    } catch (e) {
      setErreur(erreurApi(e).message);
      setEnvoi(false);
      setConfirmeSuppression(false);
    }
  }

  const annuler = `/plante?id=${encodeURIComponent(plante.id)}`;

  return (
    <div className="grille-form grille-form--seule">
      <div>
        <form
          id={ID_FORMULAIRE}
          className="carte formulaire ordre-1"
          onSubmit={(e) => {
            e.preventDefault();
            void envoyer();
          }}
        >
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
                  onChange={(e) => setEspece(e.target.value)}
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
              <div className="champ">
                <label className="etiquette" htmlFor="piece">
                  Pièce
                </label>
                <select id="piece" value={piece} onChange={(e) => changerPiece(e.target.value)}>
                  {inventaire.pieces.map((p) => (
                    <option value={p.entity_id} key={p.entity_id}>
                      {p.estimee ? `${p.label} (estimée)` : p.label}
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

          {montreExterieur && (
            <section className="form-section" aria-labelledby="titre-exterieur">
              <h2 id="titre-exterieur">Plante d&apos;extérieur</h2>
              <p className="chapeau">
                Où elle vit dehors, comment elle passe l&apos;hiver et ce que les prévisions doivent surveiller.
              </p>
              <div className="champs">
                {dehors && (
                  <div className="champ">
                    <label className="etiquette" htmlFor="zone">
                      Zone
                    </label>
                    <select id="zone" value={zone} onChange={(e) => setZone(e.target.value)} required>
                      {(pieceChoisie?.zones ?? []).map((z) => (
                        <option value={z.id} key={z.id}>
                          {z.label}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="champ">
                  <label className="etiquette" htmlFor="mode">
                    Culture
                  </label>
                  <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)}>
                    <option value="">Non renseignée</option>
                    <option value="pot">En pot</option>
                    <option value="pleine_terre">En pleine terre</option>
                  </select>
                </div>
                <div className="champ">
                  <label className="etiquette" htmlFor="hivernage">
                    Hivernage
                  </label>
                  <select id="hivernage" value={hivernage} onChange={(e) => setHivernage(e.target.value)}>
                    <option value="">Non renseigné</option>
                    <option value="rentrer">La rentrer</option>
                    <option value="proteger">La protéger dehors</option>
                    <option value="dehors">La laisser dehors</option>
                  </select>
                </div>
                {hivernage === "rentrer" && (
                  <div className="champ">
                    <label className="etiquette" htmlFor="piece-hiver">
                      Pièce d&apos;hiver
                    </label>
                    <select id="piece-hiver" value={pieceHiver} onChange={(e) => setPieceHiver(e.target.value)} required>
                      <option value="">Choisis une pièce</option>
                      {piecesInterieures.map((p) => (
                        <option value={p.entity_id} key={p.entity_id}>
                          {p.label}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <div className="champ">
                  <label className="etiquette" htmlFor="arrosage-exterieur">
                    Arrosage dehors (facultatif)
                  </label>
                  <input
                    id="arrosage-exterieur"
                    value={arrosageExterieur}
                    onChange={(e) => setArrosageExterieur(e.target.value)}
                    placeholder="Ex. : tolère la sécheresse"
                  />
                </div>
                <div className="champ">
                  <label className="etiquette" htmlFor="fragile-vent">
                    <input
                      id="fragile-vent"
                      type="checkbox"
                      checked={fragileVent}
                      onChange={(e) => setFragileVent(e.target.checked)}
                    />{" "}
                    Fragile au vent (alerte vent fort, orage et grêle)
                  </label>
                </div>
              </div>
            </section>
          )}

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
                    placeholder={
                      plante.exigences[cle].source === "espece" && plante.exigences[cle].valeur !== null
                        ? `fiche : ${nombreFr(plante.exigences[cle].valeur as number)}`
                        : seuilsPiece !== null
                          ? `pièce : ${nombreFr(seuilsPiece[cle])}`
                          : "pièce"
                    }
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
            <button
              type="button"
              className="bouton bouton--second"
              style={{ marginRight: "auto", color: "var(--rouge)" }}
              onClick={() => setConfirmeSuppression(true)}
            >
              Retirer de l&apos;Inventaire
            </button>
            <Link href={annuler} className="bouton bouton--second">
              Annuler
            </Link>
            <button type="submit" className="bouton" disabled={envoi}>
              <Icone nom="check" taille={20} />
              {envoi ? "Enregistrement…" : "Enregistrer dans l'Inventaire"}
            </button>
          </div>
        </form>
      </div>

      {confirmeSuppression && (
        <div className="voile">
          <div className="feuille" role="alertdialog" aria-modal="true" aria-labelledby="titre-retrait">
            <span className="poignee" aria-hidden="true" />
            <div className="feuille-tete">
              <div className="texte">
                <h2 id="titre-retrait">Retirer {plante.nom} ?</h2>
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
