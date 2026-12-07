// Dialogue avec l'expert (issue #110, ADR 0012): opened from a plant's fiche,
// the plant is always chosen by Arnaud, never guessed from the photo.

"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { Cadre } from "@/components/Cadre";
import { DemanderExpert } from "@/components/DemanderExpert";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { useEcran } from "@/lib/hooks";
import type { Fiche } from "@/lib/types";

function ExpertInterne() {
  const parametres = useSearchParams();
  const id = parametres.get("id") ?? "";
  const fiche = useEcran<Fiche>(id === "" ? null : `/inventory/plants/${encodeURIComponent(id)}`);
  const plante = fiche.donnees?.plante ?? null;

  return (
    <Cadre
      titre="Demander à l'expert"
      retour={{ href: `/plante?id=${encodeURIComponent(id)}`, libelle: "Retour à la fiche" }}
      fil={[
        { href: "/inventaire", libelle: "Inventaire" },
        ...(plante !== null ? [{ href: `/plante?id=${encodeURIComponent(plante.id)}`, libelle: plante.nom }] : []),
        { libelle: "Expert" },
      ]}
    >
      {id === "" && <FeuilleAttente vide="Aucune plante demandée : ouvre l'expert depuis la fiche d'une plante." />}
      <FeuilleAttente chargement={fiche.chargement} erreur={fiche.erreur} />
      {plante !== null && <DemanderExpert plante={plante.id} nom={plante.nom} />}
    </Cadre>
  );
}

export default function ExpertPage() {
  // useSearchParams needs a Suspense boundary under static export.
  return (
    <Suspense fallback={<FeuilleAttente chargement />}>
      <ExpertInterne />
    </Suspense>
  );
}
