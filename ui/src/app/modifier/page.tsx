// E4 édition : la fiche existante pré-remplit le formulaire ; les seuils
// à source « plante » y sont, les autres restent vides (héritage).

"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormulairePlante } from "@/components/FormulairePlante";
import { PlancheAttente } from "@/components/PlancheAttente";
import { Onglets } from "@/components/Onglets";
import { useEcran } from "@/lib/hooks";
import type { Fiche, Inventaire } from "@/lib/types";

function ModifierInterne() {
  const parametres = useSearchParams();
  const id = parametres.get("id") ?? "";
  const inventaire = useEcran<Inventaire>("/inventory");
  const fiche = useEcran<Fiche>(id === "" ? "/inventory" : `/inventory/plants/${encodeURIComponent(id)}`);

  const erreur = inventaire.erreur ?? (id === "" ? "Aucune plante demandée." : fiche.erreur);

  return (
    <main className="planche planche-entre">
      <div className="cartouche">
        <Link
          href={id === "" ? "/" : `/plante?id=${encodeURIComponent(id)}`}
          className="retour"
          aria-label="Retour à la fiche"
        >
          ←
        </Link>
        <h1>Modifier</h1>
      </div>
      {erreur !== null && <PlancheAttente erreur={erreur} />}
      {(inventaire.chargement || (id !== "" && fiche.chargement)) && <PlancheAttente chargement />}
      {inventaire.donnees !== null && (id === "" || fiche.donnees !== null) && (
        <FormulairePlante inventaire={inventaire.donnees} plante={fiche.donnees?.plante ?? null} />
      )}
      <Onglets />
    </main>
  );
}

export default function ModifierPage() {
  // useSearchParams needs a Suspense boundary under static export.
  return (
    <Suspense fallback={<main className="planche"><PlancheAttente chargement /></main>}>
      <ModifierInterne />
    </Suspense>
  );
}
