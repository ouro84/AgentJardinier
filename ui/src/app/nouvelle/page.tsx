// E4 - Nouvelle plante. The Inventaire provides the rooms (measured, SPEC
// fait loi) and the species already tracked for the autocomplete.

"use client";

import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { FormulairePlante, ID_FORMULAIRE } from "@/components/FormulairePlante";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Icone } from "@/components/Icone";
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
        <>
          <Link href="/inventaire" className="bouton bouton--second seulement-desktop">
            Annuler
          </Link>
          <button type="submit" form={ID_FORMULAIRE} className="bouton seulement-desktop">
            <Icone nom="check" taille={20} />
            Enregistrer
          </button>
        </>
      }
    >
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {chargement && <FeuilleAttente chargement />}
      {donnees !== null && <FormulairePlante inventaire={donnees} />}
    </Cadre>
  );
}
