// E4 - Nouvelle plante. L'Inventaire fournit les pièces (mesurées, SPEC
// fait loi) et les espèces déjà suivies pour l'autocomplétion.

"use client";

import Link from "next/link";
import { FormulairePlante } from "@/components/FormulairePlante";
import { PlancheAttente } from "@/components/PlancheAttente";
import { Onglets } from "@/components/Onglets";
import { useEcran } from "@/lib/hooks";
import type { Inventaire } from "@/lib/types";

export default function NouvellePage() {
  const { donnees, erreur, chargement } = useEcran<Inventaire>("/inventory");

  return (
    <main className="planche planche-entre">
      <div className="cartouche">
        <Link href="/" className="retour" aria-label="Retour à l'Inventaire">
          ←
        </Link>
        <h1>Nouvelle plante</h1>
      </div>
      {erreur !== null && <PlancheAttente erreur={erreur} />}
      {chargement && <PlancheAttente chargement />}
      {donnees !== null && <FormulairePlante inventaire={donnees} />}
      <Onglets />
    </main>
  );
}
