// "Régénérer l'illustration": drops both images of the species and queues a
// new generation; the SVG shows again until the new image exists.

"use client";

import { useState } from "react";
import { apiPost } from "@/lib/api";

export function BoutonRegenerer({ cle }: { cle: string }) {
  const [etat, setEtat] = useState<"repos" | "envoi" | "lance" | "erreur">("repos");

  async function regenerer() {
    setEtat("envoi");
    try {
      await apiPost(`/illustrations/${cle}/regenerate`, {});
      setEtat("lance");
    } catch {
      setEtat("erreur");
    }
  }

  return (
    <p className="regenerer">
      <button type="button" className="lien-discret" onClick={regenerer} disabled={etat === "envoi" || etat === "lance"}>
        Régénérer l&apos;illustration
      </button>
      {etat === "lance" && <span role="status"> Génération lancée, l&apos;image revient dans une minute.</span>}
      {etat === "erreur" && <span role="alert"> Impossible de relancer la génération.</span>}
    </p>
  );
}
