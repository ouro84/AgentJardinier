// E6 mobile - Observatoire « Boucle » en page pleine. Le même monde que
// le panneau vis-à-vis du desktop : un seul composant, deux présentations.

"use client";

import { BouclePanel } from "@/components/BouclePanel";
import { Onglets } from "@/components/Onglets";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { useEcran } from "@/lib/hooks";
import type { Activite, Inventaire } from "@/lib/types";

export default function BouclePage() {
  const inventaire = useEcran<Inventaire>("/inventory");
  const activite = useEcran<Activite>("/activity");

  const erreur = inventaire.erreur ?? activite.erreur;

  return (
    <main className="folio feuille-entre">
      <p className="tete-mono">
        <span>AgentJardinier · Folio</span>
        <span>Observatoire</span>
      </p>
      <BouclePanel
        inventaire={inventaire.donnees}
        activite={activite.donnees}
        chargementActivite={activite.chargement}
      />
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {inventaire.chargement && <FeuilleAttente chargement />}
      <Onglets />
    </main>
  );
}
