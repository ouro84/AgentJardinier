// E4 - Nouvelle plante, by photo (issue #21 PR C, shape brief 2026-11-29):
// the Inventaire provides the rooms (measured, SPEC fait loi) and the names
// already taken; the agent's memory provides everything else (ADR 0008).

"use client";

import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { AjoutParPhoto } from "@/components/AjoutParPhoto";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { useEcran } from "@/lib/hooks";
import type { Inventaire } from "@/lib/types";

export default function NouvellePage() {
  const { donnees, erreur, chargement } = useEcran<Inventaire>("/inventory");

  return (
    <Cadre
      titre="Ajouter une plante"
      retour={{ href: "/inventaire", libelle: "Retour à l'Inventaire" }}
      fil={[{ href: "/inventaire", libelle: "Inventaire" }, { libelle: "Nouvelle plante" }]}
      actions={
        <Link href="/inventaire" className="bouton bouton--second seulement-desktop">
          Annuler
        </Link>
      }
    >
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {chargement && <FeuilleAttente chargement />}
      {donnees !== null && <AjoutParPhoto inventaire={donnees} />}
    </Cadre>
  );
}
