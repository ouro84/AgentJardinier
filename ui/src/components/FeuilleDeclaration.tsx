// E5 - Déclaration express: a bottom sheet under the thumb on mobile, a
// centred dialog on desktop. The gesture "I'm in front of the plant": one
// of the five acted types, when, an optional note -> POST /declarations.
// Opened from a fiche tile (plant + type preset) or from "Déclarer un soin"
// (plant and type chosen here).

"use client";

import { useEffect, useRef, useState } from "react";
import { Icone, type NomIcone } from "./Icone";
import { ApiError, apiPost } from "@/lib/api";
import { erreurApi } from "@/lib/validation";
import type { Piece } from "@/lib/types";
import { hierSoir } from "@/lib/format";
import { TYPES_DECLARATION } from "@/lib/etat";
import { motDeclaration } from "@/lib/mots";

export const ICONES_SOIN: Record<string, NomIcone> = {
  arrosage: "water_drop",
  rempotage: "potted_plant",
  taille: "content_cut",
  bouturage: "grass",
  engrais: "eco",
  rentree: "arrow_back",
  sortie: "logout",
};

export function FeuilleDeclaration({
  plantes,
  planteId,
  type,
  onClose,
  onValide,
}: {
  plantes: { id: string; nom: string }[];
  planteId?: string;
  type?: string;
  onClose: () => void;
  onValide: (type: string, planteNom: string) => void;
}) {
  const [choixPlante, setChoixPlante] = useState(planteId ?? plantes[0]?.id ?? "");
  const [choixType, setChoixType] = useState<string>(type ?? "arrosage");
  const [quand, setQuand] = useState<"maintenant" | "hier">("maintenant");
  const [note, setNote] = useState("");
  const [echec, setEchec] = useState(false);
  const [envoi, setEnvoi] = useState(false);
  const feuille = useRef<HTMLDivElement>(null);
  const planteNom = plantes.find((p) => p.id === choixPlante)?.nom ?? "";

  useEffect(() => {
    const premier = feuille.current?.querySelector<HTMLElement>("button, select, input");
    premier?.focus();
    function touche(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [onClose]);

  async function valider() {
    setEnvoi(true);
    setEchec(false);
    try {
      await apiPost("/declarations", {
        plante: choixPlante,
        type: choixType,
        date: quand === "hier" ? hierSoir() : undefined,
        note: note.trim() === "" ? undefined : note.trim(),
      });
      onValide(choixType, planteNom);
    } catch {
      // The platform's raw message never reaches the screen: the gesture
      // fails in French and the button is the retry.
      setEchec(true);
      setEnvoi(false);
    }
  }

  return (
    <div
      className="voile"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="feuille"
        role="dialog"
        aria-modal="true"
        aria-labelledby="titre-declaration"
        ref={feuille}
      >
        <span className="poignee" aria-hidden="true" />
        <div className="feuille-tete">
          <div className="texte">
            <h2 id="titre-declaration">
              {planteId !== undefined ? `${motDeclaration(choixType)} — ${planteNom}` : "Déclarer un soin"}
            </h2>
            <p>Ce que les Sources ne voient pas nourrit la Boucle.</p>
          </div>
          <button type="button" className="retour-rond" onClick={onClose} aria-label="Fermer">
            <Icone nom="close" taille={22} />
          </button>
        </div>

        {planteId === undefined && (
          <div className="champ">
            <label className="etiquette" htmlFor="plante-declaree">
              Plante
            </label>
            <select id="plante-declaree" value={choixPlante} onChange={(e) => setChoixPlante(e.target.value)}>
              {plantes.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nom}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="champ">
          <span className="etiquette" id="type-soin">
            Soin
          </span>
          <div className="choix-types" role="group" aria-labelledby="type-soin">
            {TYPES_DECLARATION.map((t) => (
              <button
                type="button"
                key={t}
                className="choix-type"
                aria-pressed={choixType === t}
                onClick={() => setChoixType(t)}
              >
                <Icone nom={ICONES_SOIN[t] ?? "check"} taille={22} />
                {motDeclaration(t)}
              </button>
            ))}
          </div>
        </div>

        <div className="champ">
          <span className="etiquette" id="quand-soin">
            Quand
          </span>
          <div className="segments" role="group" aria-labelledby="quand-soin">
            <button type="button" aria-pressed={quand === "maintenant"} onClick={() => setQuand("maintenant")}>
              Maintenant
            </button>
            <button type="button" aria-pressed={quand === "hier"} onClick={() => setQuand("hier")}>
              Hier soir
            </button>
          </div>
        </div>

        <div className="champ">
          <label className="etiquette" htmlFor="note-soin">
            Note (facultative)
          </label>
          <input
            id="note-soin"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Ex. : 1 L d'eau reposée"
          />
        </div>

        {echec && (
          <p className="erreur" role="alert">
            <Icone nom="warning" taille={18} />
            La Déclaration n&apos;a pas été enregistrée. Réessaie.
          </p>
        )}

        <div className="feuille-pied">
          <button type="button" className="bouton bouton--second" onClick={onClose} disabled={envoi}>
            Annuler
          </button>
          <button
            type="button"
            className="bouton"
            onClick={() => void valider()}
            disabled={envoi || choixPlante === ""}
          >
            <Icone nom="check" taille={20} />
            {envoi ? "Enregistrement…" : `Déclarer ${motDeclaration(choixType).toLowerCase()}`}
          </button>
        </div>
      </div>
    </div>
  );
}

// ADR 0014: a rentrée or a sortie is a Declaration carrying the arrival
// (an indoor room, or a Zone) that also moves the plant in the Inventaire.
export function FeuilleMouvement({
  plante,
  pieces,
  type,
  onClose,
  onValide,
}: {
  plante: { id: string; nom: string; piece_hiver: string | null };
  pieces: Piece[];
  type: "rentree" | "sortie";
  onClose: () => void;
  onValide: (type: string, planteNom: string) => void;
}) {
  // Rentrée: an indoor room, the winter room by default. Sortie: a Zone.
  const destinations =
    type === "rentree"
      ? pieces.filter((p) => !p.exterieure).map((p) => ({ id: p.entity_id, libelle: p.label }))
      : pieces
          .filter((p) => p.exterieure)
          .flatMap((p) => p.zones.map((z) => ({ id: z.id, libelle: `${z.label} · ${p.label}` })));
  const parDefaut =
    destinations.find((d) => d.id === plante.piece_hiver)?.id ?? destinations[0]?.id ?? "";
  const [destination, setDestination] = useState(parDefaut);
  const [note, setNote] = useState("");
  const [echec, setEchec] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const feuille = useRef<HTMLDivElement>(null);

  useEffect(() => {
    feuille.current?.querySelector<HTMLElement>("button, select, input")?.focus();
    function touche(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [onClose]);

  async function valider() {
    setEnvoi(true);
    setEchec(null);
    try {
      await apiPost("/declarations", {
        plante: plante.id,
        type,
        piece: destination,
        note: note.trim() === "" ? undefined : note.trim(),
      });
      onValide(type, plante.nom);
    } catch (e) {
      // A refused move (422: already there, unknown destination) is told
      // apart from a failure worth retrying.
      setEchec(
        e instanceof ApiError && e.status === 422
          ? "Déplacement refusé : la plante est déjà là, ou la destination ne convient pas."
          : erreurApi(e).message,
      );
      setEnvoi(false);
    }
  }

  const libelleDestination = type === "rentree" ? "Pièce d'arrivée" : "Zone d'arrivée";
  return (
    <div
      className="voile"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="feuille" role="dialog" aria-modal="true" aria-labelledby="titre-mouvement" ref={feuille}>
        <span className="poignee" aria-hidden="true" />
        <div className="feuille-tete">
          <div className="texte">
            <h2 id="titre-mouvement">
              {motDeclaration(type)} — {plante.nom}
            </h2>
            <p>La plante change de lieu : son climat et ses alertes suivent.</p>
          </div>
          <button type="button" className="retour-rond" onClick={onClose} aria-label="Fermer">
            <Icone nom="close" taille={22} />
          </button>
        </div>
        <div className="champ">
          <label className="etiquette" htmlFor="destination-mouvement">
            {libelleDestination}
          </label>
          <select
            id="destination-mouvement"
            value={destination}
            onChange={(e) => setDestination(e.target.value)}
          >
            {destinations.map((d) => (
              <option value={d.id} key={d.id}>
                {d.libelle}
              </option>
            ))}
          </select>
        </div>
        <div className="champ">
          <label className="etiquette" htmlFor="note-mouvement">
            Note (facultative)
          </label>
          <input
            id="note-mouvement"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Ex. : gel annoncé cette nuit"
          />
        </div>
        {echec !== null && (
          <p className="erreur" role="alert">
            <Icone nom="warning" taille={18} />
            {echec}
          </p>
        )}
        <div className="feuille-pied">
          <button type="button" className="bouton bouton--second" onClick={onClose} disabled={envoi}>
            Annuler
          </button>
          <button
            type="button"
            className="bouton"
            onClick={() => void valider()}
            disabled={envoi || destination === ""}
          >
            <Icone nom="check" taille={20} />
            {envoi ? "Enregistrement…" : `Déclarer ${motDeclaration(type).toLowerCase()}`}
          </button>
        </div>
      </div>
    </div>
  );
}

export function Toast({ message, onFin }: { message: string; onFin: () => void }) {
  useEffect(() => {
    const minuteur = window.setTimeout(onFin, 4000);
    return () => window.clearTimeout(minuteur);
  }, [onFin]);
  return (
    <div className="toast" role="status">
      <Icone nom="check_circle" taille={20} />
      {message}
    </div>
  );
}
