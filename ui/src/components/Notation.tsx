// One-tap relevance rating of a Sollicitation (P9): the Sollicitation stays
// the rated unit (glossaire, M5). Append-only on the server; the caller
// refetches so the truth (and the stats) come back from the API.

"use client";

import { useState } from "react";
import { Icone } from "./Icone";
import { apiPost } from "@/lib/api";
import type { SollicitationJournal } from "@/lib/types";

export function Notation({
  sollicitation,
  onNote,
  libelle = "Pertinence :",
}: {
  sollicitation: SollicitationJournal;
  onNote: () => void;
  libelle?: string;
}) {
  const [envoi, setEnvoi] = useState(false);
  const [echec, setEchec] = useState(false);
  const note = sollicitation.notation;

  async function noter(pertinent: boolean) {
    setEnvoi(true);
    setEchec(false);
    try {
      await apiPost(`/solicitations/${sollicitation.id}/rating`, { pertinent });
      onNote();
    } catch {
      setEchec(true);
    }
    setEnvoi(false);
  }

  return (
    <div className="notation">
      <span className="libelle">
        {echec ? "La note n'est pas partie. Réessayez." : note === null ? libelle : note.pertinent ? "Noté pertinent" : "Noté non pertinent"}
      </span>
      <button
        type="button"
        className="bouton-note bouton-note--oui"
        aria-pressed={note?.pertinent === true}
        disabled={envoi}
        onClick={() => void noter(true)}
      >
        <Icone nom="thumb_up" taille={16} />
        Pertinent
      </button>
      <button
        type="button"
        className="bouton-note bouton-note--non"
        aria-pressed={note?.pertinent === false}
        disabled={envoi}
        onClick={() => void noter(false)}
      >
        <Icone nom="thumb_down" taille={16} />
        Non pertinent
      </button>
    </div>
  );
}
