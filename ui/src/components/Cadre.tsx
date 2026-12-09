// The app shell (DA v3, grilling 2026-11-28): sidebar at ≥1024px (brand, the
// four entries, the Sources health box, the PIN session) and a bottom nav
// under the thumb below it. Every screen hangs its header and body here.

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Icone, type NomIcone } from "./Icone";
import { SelecteurStyle } from "./SelecteurStyle";
import { apiFetch } from "@/lib/api";
import { purgerToken } from "@/lib/auth";
import { ageCourt } from "@/lib/format";
import type { Activite } from "@/lib/types";

const ENTREES: { href: string; libelle: string; court: string; icone: NomIcone; racines: string[] }[] = [
  { href: "/", libelle: "Tableau de bord", court: "Accueil", icone: "grid_view", racines: ["/"] },
  {
    href: "/inventaire",
    libelle: "Inventaire",
    court: "Inventaire",
    icone: "potted_plant",
    racines: ["/inventaire", "/plante", "/nouvelle", "/modifier", "/expert"],
  },
  { href: "/plan", libelle: "Plan", court: "Plan", icone: "map", racines: ["/plan"] },
  { href: "/boucle", libelle: "Boucle", court: "Boucle", icone: "sensors", racines: ["/boucle"] },
  { href: "/journal", libelle: "Journal", court: "Journal", icone: "history", racines: ["/journal"] },
];

function courant(chemin: string, racines: string[]): boolean {
  const propre = chemin.replace(/\/$/, "") || "/";
  return racines.some((r) => (r === "/" ? propre === "/" : propre.startsWith(r)));
}

export function Logo({ taille = 24 }: { taille?: number }) {
  return <Icone nom="potted_plant" taille={taille} />;
}

function EncartSources() {
  const [activite, setActivite] = useState<Activite | null>(null);
  useEffect(() => {
    let vivant = true;
    apiFetch<Activite>("/activity")
      .then((a) => {
        if (vivant) setActivite(a);
      })
      .catch(() => {
        // the box stays quiet: each screen states its own error
      });
    return () => {
      vivant = false;
    };
  }, []);
  if (activite === null) return null;
  const toutesOk = activite.sources.every((s) => s.ok);
  const maintenant = new Date();
  return (
    <section className="encart-sources" aria-label="Santé des Sources">
      <h2>
        Sources
        <span
          className={`point-vif${toutesOk ? "" : " point-vif--ko"}`}
          role="img"
          aria-label={toutesOk ? "Toutes les Sources répondent" : "Une Source est à revoir"}
        />
      </h2>
      <dl>
        {activite.sources.map((s) => (
          <div key={s.entity_id}>
            <dt>{s.label}</dt>
            <dd className={s.ok ? undefined : "ko"}>
              {s.last_snapshot === null
                ? "aucune"
                : `${s.ok ? "ok" : "à revoir"} · ${ageCourt(s.last_snapshot, maintenant)}`}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function Cadre({
  titre,
  sousTitre,
  actions,
  fil,
  retour,
  section,
  children,
}: {
  titre: string;
  sousTitre?: React.ReactNode;
  actions?: React.ReactNode;
  fil?: { href?: string; libelle: string }[];
  retour?: { href: string; libelle: string };
  // The menu entry to highlight when it is not the one of the URL (a fiche
  // opened from the Plan keeps the Plan lit).
  section?: string;
  children: React.ReactNode;
}) {
  const cheminUrl = usePathname();
  const chemin = section ?? cheminUrl;
  const router = useRouter();

  function verrouiller() {
    purgerToken();
    router.replace("/connexion");
  }

  return (
    <div className="app">
      <aside className="barre-laterale" aria-label="Navigation">
        <Link href="/" className="marque">
          <span className="marque-logo">
            <Logo />
          </span>
          <span>
            <span className="marque-nom">AgentJardinier</span>
            <br />
            <span className="marque-sous">Jardin intérieur</span>
          </span>
        </Link>
        <nav className="nav-laterale" aria-label="Navigation principale">
          {ENTREES.map((e) => (
            <Link
              key={e.href}
              href={e.href}
              aria-current={courant(chemin, e.racines) ? "page" : undefined}
            >
              <Icone nom={e.icone} taille={22} />
              {e.libelle}
            </Link>
          ))}
        </nav>
        <EncartSources />
        <SelecteurStyle />
        <div className="pied-lateral">
          <Icone nom="lock" taille={20} />
          Session PIN
          <button type="button" onClick={verrouiller}>
            Verrouiller
          </button>
        </div>
      </aside>

      <main className="contenu">
        <header className="entete-page">
          {retour !== undefined && (
            <Link href={retour.href} className="retour-rond seulement-mobile" aria-label={retour.libelle}>
              <Icone nom="arrow_back" taille={22} />
            </Link>
          )}
          <div className="titres">
            {fil !== undefined && (
              <nav className="fil" aria-label="Fil d'Ariane">
                {fil.map((m, i) => (
                  <span key={`${m.libelle}-${i}`} style={{ display: "contents" }}>
                    {i > 0 && <span aria-hidden="true">/</span>}
                    {m.href !== undefined ? (
                      <Link href={m.href}>{m.libelle}</Link>
                    ) : (
                      <span aria-current="page">{m.libelle}</span>
                    )}
                  </span>
                ))}
              </nav>
            )}
            <h1>{titre}</h1>
            {sousTitre !== undefined && <div className="sous-titre">{sousTitre}</div>}
          </div>
          {actions !== undefined && <div className="actions-page">{actions}</div>}
        </header>
        <div className="corps-page">{children}</div>
      </main>

      <nav className="nav-basse" aria-label="Navigation principale">
        {ENTREES.map((e) => (
          <Link key={e.href} href={e.href} aria-current={courant(chemin, e.racines) ? "page" : undefined}>
            <Icone nom={e.icone} taille={22} />
            {e.court}
          </Link>
        ))}
      </nav>
    </div>
  );
}
