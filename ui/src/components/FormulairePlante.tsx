// E4 - Formulaire plante (add / edit), Stitch "Formulaire plante": writes
// the Inventaire YAML in the volume (POST/PUT, validation + reload on the
// API side, grilling Q1). Autocomplete = species already in the Inventaire
// (grilling Q10); picking a tracked species takes over its settings
// (thresholds, group, descriptions). An empty threshold = inherit from the
// room (the placeholders show the room's resolution). The photo prefill
// (P8) waits for M4: shown, disabled.

"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Icone } from "./Icone";
import { apiDelete, apiPost, apiPut } from "@/lib/api";
import { nombreFr } from "@/lib/format";
import { MATIERES_POT_CHOICES } from "@/lib/mots";
import type { Inventaire, Plante, PlantInput } from "@/lib/types";

export const ID_FORMULAIRE = "formulaire-plante";

const SEUILS = [
  ["air_sec", "Air sec · min (% HR)"] as const,
  ["air_humide", "Air humide · max (% HR)"] as const,
  ["froid", "Froid · min (°C)"] as const,
  ["chaud", "Chaud · max (°C)"] as const,
];

function nombre(texte: string): number | undefined {
  const nettoie = texte.trim().replace(",", ".");
  if (nettoie === "") return undefined;
  const valeur = Number(nettoie);
  return Number.isFinite(valeur) ? valeur : undefined;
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

  const [nom, setNom] = useState(plante?.nom ?? "");
  const [espece, setEspece] = useState(plante?.espece ?? "");
  const [piece, setPiece] = useState(plante?.piece ?? inventaire.pieces[0]?.entity_id ?? "");
  const [seuils, setSeuils] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      SEUILS.map(([cle]) => [
        cle,
        plante !== undefined && plante !== null && plante.exigences[cle].source === "plante"
          ? String(plante.exigences[cle].valeur)
          : "",
      ]),
    ),
  );
  const [groupe, setGroupe] = useState(plante?.groupe ?? "");
  const [lumiere, setLumiere] = useState(plante?.lumiere ?? "");
  const [arrosage, setArrosage] = useState(plante?.arrosage ?? "");
  const [saisonnalite, setSaisonnalite] = useState(plante?.saisonnalite ?? "");
  const [pot, setPot] = useState(plante?.pot ?? "");
  const [note, setNote] = useState(plante?.note ?? "");
  const [emplacement, setEmplacement] = useState(plante?.emplacement ?? "");
  const [potMatiere, setPotMatiere] = useState<string>(plante?.pot_matiere ?? "");
  const [dateAcquisition, setDateAcquisition] = useState(plante?.date_acquisition ?? "");
  const [substrat, setSubstrat] = useState(plante?.substrat ?? "");
  const [humiditeCible, setHumiditeCible] = useState(
    plante?.humidite_cible !== null && plante?.humidite_cible !== undefined ? String(plante.humidite_cible) : "",
  );
  const [repris, setRepris] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const [confirmeSuppression, setConfirmeSuppression] = useState(false);

  const especesConnues = useMemo(
    () => Array.from(new Set(inventaire.plants.map((p) => p.espece))).sort((a, b) => a.localeCompare(b)),
    [inventaire],
  );

  const resolutionPiece = useMemo(() => {
    const source = inventaire.plants.find((p) => p.piece === piece) ?? null;
    return source?.resolved ?? null;
  }, [inventaire, piece]);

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
    setGroupe(modele.groupe);
    setLumiere(modele.lumiere);
    setArrosage(modele.arrosage);
    setSaisonnalite(modele.saisonnalite);
    if (modele.humidite_cible !== null) setHumiditeCible(String(modele.humidite_cible));
    setRepris(
      `Réglages repris de « ${modele.nom} » (${modele.espece}), à relire.` +
        (modele.humidite_cible !== null ? " Humidité cible reprise aussi." : ""),
    );
  }

  async function envoyer() {
    if (envoi) return;
    setEnvoi(true);
    setErreur(null);
    const exigences: PlantInput["exigences"] = {};
    for (const [cle] of SEUILS) {
      const valeur = nombre(seuils[cle] ?? "");
      if (valeur !== undefined) exigences[cle] = valeur;
    }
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
      ...(nombre(humiditeCible) === undefined ? {} : { humidite_cible: nombre(humiditeCible) }),
    };
    try {
      if (edition && courante !== null) {
        await apiPut(`/inventory/plants/${encodeURIComponent(courante.id)}`, corps);
        router.push(`/plante?id=${encodeURIComponent(courante.id)}`);
      } else {
        const cree = await apiPost<{ id: string }>("/inventory/plants", corps);
        router.push(`/plante?id=${encodeURIComponent(cree.id)}`);
      }
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur inconnue");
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
      setErreur(e instanceof Error ? e.message : "Erreur inconnue");
      setEnvoi(false);
      setConfirmeSuppression(false);
    }
  }

  const annuler = courante !== null ? `/plante?id=${encodeURIComponent(courante.id)}` : "/inventaire";

  return (
    <div className="grille-form">
      <div>
        <section className="carte ordre-2" aria-labelledby="titre-photo">
          <div className="carte-tete">
            <Icone nom="photo_camera" taille={24} />
            <h2 id="titre-photo">Analyse photo</h2>
            <span className="etiquette-m4">M4</span>
          </div>
          <p className="texte-carte" style={{ marginBottom: 14 }}>
            Bientôt : une photo de la plante, l&apos;agent reconnaît l&apos;espèce et préremplit les
            seuils issus de la connaissance de domaine. Disponible avec la Source image.
          </p>
          <div className="photo-m4" aria-disabled="true">
            <span className="rond">
              <Icone nom="photo_camera" taille={28} />
            </span>
            <b>Préremplissage par photo indisponible</b>
            <span style={{ fontSize: 13 }}>Arrive avec le jalon M4</span>
          </div>
        </section>
        <section className="carte ordre-3" aria-labelledby="titre-regle">
          <div className="carte-tete">
            <Icone nom="info" taille={22} />
            <h2 id="titre-regle" style={{ fontSize: 18 }}>
              Des seuils révisables
            </h2>
          </div>
          <p className="texte-carte">
            Les seuils sont des données que vous éditez ici, jamais de la logique codée en dur. Un
            seuil laissé vide hérite de la pièce ; les règles d&apos;État s&apos;ajustent au cycle
            suivant.
          </p>
        </section>
      </div>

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
                <input id="nom" value={nom} onChange={(e) => setNom(e.target.value)} placeholder="Ex. : Grand Pothos" required />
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
            <p className="chapeau">Les limites que lisent les règles d&apos;État. Vide = héritage de la pièce.</p>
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
                    onChange={(e) => setSeuils({ ...seuils, [cle]: e.target.value })}
                    inputMode="decimal"
                    placeholder={resolutionPiece !== null ? `hérité : ${nombreFr(resolutionPiece[cle])}` : "hérité"}
                  />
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
                  onChange={(e) => setHumiditeCible(e.target.value)}
                  inputMode="decimal"
                  placeholder="Ex. : 65"
                />
                <p className="aide">Repère, n&apos;ouvre pas d&apos;État : la règle reste sur le seuil min.</p>
              </div>
              <div className="champ">
                <label className="etiquette" htmlFor="groupe">
                  Groupe d&apos;arrosage
                </label>
                <select id="groupe" value={groupe} onChange={(e) => setGroupe(e.target.value)} required>
                  <option value="" disabled>
                    Choisir…
                  </option>
                  <option value="A">A · terreau jamais sec</option>
                  <option value="B">B · frais, léger séchage</option>
                  <option value="C">C · séchage complet</option>
                  <option value="D">D · très épisodique</option>
                </select>
                <p className="aide">Le rythme d&apos;arrosage en découle selon la saison.</p>
              </div>
            </div>
          </section>

          <section className="form-section" aria-labelledby="titre-entretien">
            <h2 id="titre-entretien">Entretien</h2>
            <p className="chapeau">Les descriptifs que l&apos;agent relit pour formuler ses Conseils.</p>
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
                  required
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
                  placeholder="Le geste et le signal"
                  required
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
                  placeholder="Repos, croissance, fenêtres"
                  required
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
              <button type="button" className="bouton bouton--second" onClick={() => setConfirmeSuppression(false)}>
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
