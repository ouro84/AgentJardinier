// Navigation principale : 2 onglets (Inventaire, Boucle) - le contrat
// acté. Le lien Journal vit dans l'observatoire (E6), pas dans la nav.

"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function Onglets() {
  const chemin = usePathname();
  return (
    <nav className="onglets" aria-label="Navigation principale">
      <Link href="/" className="onglet" aria-current={chemin === "/" ? "page" : undefined}>
        Inventaire
      </Link>
      <Link
        href="/boucle"
        className="onglet"
        aria-current={chemin === "/boucle" ? "page" : undefined}
      >
        Boucle
      </Link>
    </nav>
  );
}
