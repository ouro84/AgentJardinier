// E4 - Formulaire plante (ajout / édition) : écrit le YAML de l'Inventaire
// en volume (POST/PUT, validation + rechargement côté API, grilling Q1).
// Autocomplétion = espèces de l'Inventaire (grilling Q10) ; choisir une
// espèce déjà suivie reprend ses réglages (seuils, groupe, descriptifs).
// Un seuil laissé vide = héritage pièce (les placeholders montent la
// résolution de la pièce).

"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiDelete, apiPost, apiPut } from "@/lib/api";
import { nombreFr } from "@/lib/format";
import { MATIERES_POT_CHOICES } from "@/lib/mots";
import type { Inventaire, Plante, PlantInput } from "@/lib/types";

const SEUILS = [
  ["air_sec", "Air sec min (% HR)"] as const,
  ["air_humide", "Air humide max (% HR)"] as const,
  ["froid", "Froid min (°C)"] as const,
  ["chaud", "Chaud max (°C)"] as const,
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
  const [seuils, setSeuils] = useState<Record<string, string>>(
    () =>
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
    plante?.humidite_cible !== null && plante?.humidite_cible !== undefined
      ? String(plante.humidite_cible)
      : "",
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
      `Réglages repris de « ${modele.nom} » (${modele.espece}) — à relire.` +
        (modele.humidite_cible !== null ? " Cible d'humidité reprise aussi." : ""),
    );
  }

  async function envoyer() {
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
      router.push("/");
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur inconnue");
      setEnvoi(false);
      setConfirmeSuppression(false);
    }
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void envoyer();
      }}
    >
      <div className="champ">
        <label className="etiquette" htmlFor="nom">
          Nom d&apos;usage
        </label>
        <input
          id="nom"
          value={nom}
          onChange={(e) => setNom(e.target.value)}
          placeholder="Ex. : Grand Pothos"
          required
        />
      </div>

      <div className="champ">
        <label className="etiquette" htmlFor="espece">
          Espèce (nom latin)
        </label>
        <input
          id="espece"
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
        {repris !== null && <p className="aide">{repris}</p>}
      </div>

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
        <label className="etiquette" htmlFor="pot">
          Pot (option)
        </label>
        <input id="pot" value={pot} onChange={(e) => setPot(e.target.value)} placeholder="Ex. : 24 cm" />
      </div>

      <div className="champs-pair section" style={{ marginTop: 12 }}>
        <div className="champ" style={{ marginTop: 0 }}>
          <label className="etiquette" htmlFor="emplacement">
            Emplacement (option)
          </label>
          <input
            id="emplacement"
            value={emplacement}
            onChange={(e) => setEmplacement(e.target.value)}
            placeholder="Ex. : près fenêtre est"
          />
        </div>
        <div className="champ" style={{ marginTop: 0 }}>
          <label className="etiquette" htmlFor="pot-matiere">
            Matière du pot (option)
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
        <div className="champ" style={{ marginTop: 0 }}>
          <label className="etiquette" htmlFor="date-acquisition">
            Acquise le (option)
          </label>
          <input
            id="date-acquisition"
            type="date"
            value={dateAcquisition}
            onChange={(e) => setDateAcquisition(e.target.value)}
          />
        </div>
        <div className="champ" style={{ marginTop: 0 }}>
          <label className="etiquette" htmlFor="humidite-cible">
            Humidité cible (option)
          </label>
          <input
            id="humidite-cible"
            value={humiditeCible}
            onChange={(e) => setHumiditeCible(e.target.value)}
            inputMode="decimal"
            placeholder="Ex. : 65"
          />
          <p className="aide">Descriptive : la règle d&apos;État reste sur le seuil min.</p>
        </div>
      </div>
      <div className="champ">
        <label className="etiquette" htmlFor="substrat">
          Substrat (option)
        </label>
        <input
          id="substrat"
          value={substrat}
          onChange={(e) => setSubstrat(e.target.value)}
          placeholder="Ex. : terreau cactus"
        />
      </div>

      <div className="champs-pair section">
        {SEUILS.map(([cle, libelle]) => (
          <div className="champ" key={cle}>
            <label className="etiquette" htmlFor={`seuil-${cle}`}>
              {libelle}
            </label>
            <input
              id={`seuil-${cle}`}
              value={seuils[cle] ?? ""}
              onChange={(e) => setSeuils({ ...seuils, [cle]: e.target.value })}
              inputMode="decimal"
              placeholder={
                resolutionPiece !== null ? `hérité : ${nombreFr(resolutionPiece[cle])}` : "hérité"
              }
            />
            <p className="aide">Vide = héritage pièce.</p>
          </div>
        ))}
      </div>

      <div className="champ">
        <label className="etiquette" htmlFor="groupe">
          Groupe d&apos;arrosage
        </label>
        <select id="groupe" value={groupe} onChange={(e) => setGroupe(e.target.value)} required>
          <option value="" disabled>
            Choisir…
          </option>
          <option value="A">A — terreau jamais sec</option>
          <option value="B">B — frais, léger séchage</option>
          <option value="C">C — séchage complet</option>
          <option value="D">D — très épisodique</option>
        </select>
      </div>

      <div className="champ">
        <label className="etiquette" htmlFor="lumiere">
          Lumière
        </label>
        <input
          id="lumiere"
          value={lumiere}
          onChange={(e) => setLumiere(e.target.value)}
          placeholder="Ex. : moyen, faible toléré longtemps"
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
          placeholder="Le geste et le signal (ce que l'agent relit)"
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

      <div className="champ">
        <label className="etiquette" htmlFor="note">
          Note (option)
        </label>
        <input id="note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Toxicité, sève, etc." />
      </div>

      {erreur !== null && <p className="erreur">{erreur}</p>}

      <div className="modal-footer">
        <Link href={courante !== null ? `/plante?id=${encodeURIComponent(courante.id)}` : "/"} className="bouton bouton--blanc">
          Annuler
        </Link>
        <button type="submit" className="bouton" disabled={envoi}>
          {envoi ? "…" : "OK"}
        </button>
      </div>

      {courante !== null && (
        <p className="section">
          <button type="button" className="bouton bouton--rouge" onClick={() => setConfirmeSuppression(true)}>
            Retirer de l&apos;Inventaire
          </button>
        </p>
      )}

      {confirmeSuppression && courante !== null && (
        <div className="modal-fond" role="dialog" aria-modal="true" aria-label="Confirmer le retrait">
          <div className="modal">
            <h2>Retirer {courante.nom} ?</h2>
            <p className="descriptif">
              La plante sort de l&apos;Inventaire. Son historique (Déclarations, Conseils) reste
              intact : c&apos;est une vérité.
            </p>
            <div className="modal-footer">
              <button type="button" className="bouton bouton--blanc" onClick={() => setConfirmeSuppression(false)}>
                Annuler
              </button>
              <button type="button" className="bouton bouton--rouge" onClick={() => void supprimer()} disabled={envoi}>
                {envoi ? "…" : "Retirer"}
              </button>
            </div>
          </div>
        </div>
      )}
    </form>
  );
}
