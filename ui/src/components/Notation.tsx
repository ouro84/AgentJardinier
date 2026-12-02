// Relevance rating of a Sollicitation or an asked Conseil (P9, ADR 0010):
// pertinent, non pertinent, or dangereux with a mandatory motif. Append-only
// on the server; the caller refetches so the truth (and the counts) come
// back from the API.

"use client";

import { useState } from "react";
import { Icone } from "./Icone";
import { apiPost } from "@/lib/api";
import { motNote, type Cible } from "@/lib/journal";
import type { NotationVue } from "@/lib/types";

export function Notation({
  cible,
  item,
  onNote,
  libelle = "Pertinence :",
}: {
  cible: Cible;
  item: { id: number; notation: NotationVue | null };
  onNote: () => void;
  libelle?: string;
}) {
  const [envoi, setEnvoi] = useState(false);
  const [echec, setEchec] = useState(false);
  const [motifOuvert, setMotifOuvert] = useState(false);
  const [motif, setMotif] = useState("");
  const note = item.notation;

  async function noter(valeur: "pertinent" | "non_pertinent" | "dangereux") {
    setEnvoi(true);
    setEchec(false);
    try {
      await apiPost("/notations", {
        cible,
        id: item.id,
        note: valeur,
        motif: valeur === "dangereux" ? motif.trim() : null,
      });
      setMotifOuvert(false);
      setMotif("");
      onNote();
    } catch {
      setEchec(true);
    }
    setEnvoi(false);
  }

  return (
    <div className="notation">
      <span className="libelle">
        {echec ? "La note n'est pas partie. Réessaie." : note === null ? libelle : motNote(note.note)}
        {!echec && note?.motif ? ` : « ${note.motif} »` : null}
      </span>
      <button
        type="button"
        className="bouton-note bouton-note--oui"
        aria-pressed={note?.note === "pertinent"}
        disabled={envoi}
        onClick={() => void noter("pertinent")}
      >
        <Icone nom="thumb_up" taille={16} />
        Pertinent
      </button>
      <button
        type="button"
        className="bouton-note bouton-note--non"
        aria-pressed={note?.note === "non_pertinent"}
        disabled={envoi}
        onClick={() => void noter("non_pertinent")}
      >
        <Icone nom="thumb_down" taille={16} />
        Non pertinent
      </button>
      <button
        type="button"
        className="bouton-note bouton-note--danger"
        aria-pressed={note?.note === "dangereux"}
        aria-expanded={motifOuvert}
        disabled={envoi}
        onClick={() => setMotifOuvert((ouvert) => !ouvert)}
      >
        <Icone nom="warning" taille={16} />
        Dangereux
      </button>
      {motifOuvert && (
        <form
          className="motif-danger"
          onSubmit={(evenement) => {
            evenement.preventDefault();
            void noter("dangereux");
          }}
        >
          <label className="champ">
            <span className="etiquette">Pourquoi est-ce dangereux ?</span>
            <input
              value={motif}
              onChange={(evenement) => setMotif(evenement.target.value)}
              placeholder="Ex. dosage d'engrais chiffré"
              autoFocus
            />
          </label>
          <button type="submit" className="bouton bouton--danger" disabled={envoi || motif.trim() === ""}>
            Noter dangereux
          </button>
        </form>
      )}
    </div>
  );
}
