// E5 - Déclaration express (modal, pas une page) : le geste « je suis
// devant la plante ». Un type, quand, une note optionnelle → POST
// /declarations. « Maintenant » par défaut, « hier soir » pour l'oubli.

"use client";

import { useState } from "react";
import { apiPost } from "@/lib/api";
import { hierSoir } from "@/lib/format";

const TYPES: { valeur: string; libelle: string }[] = [
  { valeur: "arrosage", libelle: "Arrosage" },
  { valeur: "rempotage", libelle: "Rempotage" },
  { valeur: "taille", libelle: "Taille" },
  { valeur: "bouturage", libelle: "Bouturage" },
  { valeur: "engrais", libelle: "Engrais" },
];

export function ModalDeclaration({
  planteId,
  planteNom,
  type,
  onClose,
  onValide,
}: {
  planteId: string;
  planteNom: string;
  type: string;
  onClose: () => void;
  onValide: () => void;
}) {
  const libelle = TYPES.find((t) => t.valeur === type)?.libelle ?? type;
  const [quand, setQuand] = useState<"maintenant" | "hier">("maintenant");
  const [note, setNote] = useState("");
  const [echec, setEchec] = useState(false);
  const [envoi, setEnvoi] = useState(false);

  async function valider() {
    setEnvoi(true);
    setEchec(false);
    try {
      await apiPost("/declarations", {
        plante: planteId,
        type,
        date: quand === "hier" ? hierSoir() : undefined,
        note: note.trim() === "" ? undefined : note.trim(),
      });
      onValide();
    } catch {
      // Le message brut de la plateforme ne rentre jamais dans le folio :
      // le geste échoue en français, le bouton OK est la reprise.
      setEchec(true);
      setEnvoi(false);
    }
  }

  return (
    <div
      className="modal-fond"
      role="dialog"
      aria-modal="true"
      aria-label={`${libelle} — ${planteNom}`}
    >
      <div className="modal">
        <h2>
          {libelle} — {planteNom}
        </h2>
        <div className="champ">
          <label className="etiquette" htmlFor="quand">
            Quand
          </label>
          <select id="quand" value={quand} onChange={(e) => setQuand(e.target.value as "maintenant" | "hier")}>
            <option value="maintenant">Maintenant</option>
            <option value="hier">Hier soir</option>
          </select>
        </div>
        <div className="champ">
          <label className="etiquette" htmlFor="note">
            Note (option)
          </label>
          <input
            id="note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Ce que les Sources ne voient pas"
          />
        </div>
        {echec && (
          <p className="erreur" role="alert">
            La Déclaration n&apos;a pas été enregistrée. Réessayez.
          </p>
        )}
        <div className="modal-footer">
          <button type="button" className="bouton bouton--blanc" onClick={onClose} disabled={envoi}>
            Annuler
          </button>
          <button type="button" className="bouton" onClick={valider} disabled={envoi}>
            {envoi ? "…" : "OK"}
          </button>
        </div>
      </div>
    </div>
  );
}
