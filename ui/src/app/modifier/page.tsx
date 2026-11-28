// E4 edit: the existing fiche prefills the form; thresholds whose source is
// "plante" are filled, the others stay empty (inheritance).

"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Cadre } from "@/components/Cadre";
import { FormulairePlante, ID_FORMULAIRE } from "@/components/FormulairePlante";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Icone } from "@/components/Icone";
import { useEcran } from "@/lib/hooks";
import type { Fiche, Inventaire } from "@/lib/types";

function ModifierInterne() {
  const parametres = useSearchParams();
  const id = parametres.get("id") ?? "";
  const inventaire = useEcran<Inventaire>("/inventory");
  const fiche = useEcran<Fiche>(id === "" ? null : `/inventory/plants/${encodeURIComponent(id)}`);
  const plante = fiche.donnees?.plante ?? null;
  const lienFiche = id === "" ? "/inventaire" : `/plante?id=${encodeURIComponent(id)}`;
  const erreur = inventaire.erreur ?? fiche.erreur;

  return (
    <Cadre
      titre={plante !== null ? `Modifier ${plante.nom}` : "Modifier"}
      retour={{ href: lienFiche, libelle: "Retour à la fiche" }}
      fil={[
        { href: "/inventaire", libelle: "Inventaire" },
        ...(plante !== null ? [{ href: lienFiche, libelle: plante.nom }] : []),
        { libelle: "Modifier" },
      ]}
      actions={
        <>
          <Link href={lienFiche} className="bouton bouton--second seulement-desktop">
            Annuler
          </Link>
          <button type="submit" form={ID_FORMULAIRE} className="bouton seulement-desktop">
            <Icone nom="check" taille={20} />
            Enregistrer
          </button>
        </>
      }
    >
      {id === "" && <FeuilleAttente vide="Aucune plante demandée : choisissez-la dans l'Inventaire." />}
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {(inventaire.chargement || fiche.chargement) && erreur === null && <FeuilleAttente chargement />}
      {inventaire.donnees !== null && plante !== null && (
        <FormulairePlante inventaire={inventaire.donnees} plante={plante} />
      )}
    </Cadre>
  );
}

export default function ModifierPage() {
  // useSearchParams needs a Suspense boundary under static export.
  return (
    <Suspense fallback={<FeuilleAttente chargement />}>
      <ModifierInterne />
    </Suspense>
  );
}
