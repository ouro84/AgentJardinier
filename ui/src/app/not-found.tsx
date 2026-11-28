// 404 - an unknown address gets the herbier world too (exported as
// 404.html, served by FastAPI with status 404). No auth needed: it only
// points back to the Tableau de bord.

import Link from "next/link";
import { Icone } from "@/components/Icone";

export default function PageIntrouvable() {
  return (
    <main className="ecran-pin">
      <div className="carte-pin">
        <span className="logo">
          <Icone nom="potted_plant" taille={30} />
        </span>
        <h1>Page introuvable</h1>
        <p className="consigne">Cette adresse ne mène à aucune page de l&apos;app.</p>
        <Link href="/" className="bouton" style={{ marginTop: 22 }}>
          <Icone nom="grid_view" taille={20} />
          Retour au tableau de bord
        </Link>
        <p className="pied-pin">AgentJardinier · jardin intérieur</p>
      </div>
    </main>
  );
}
