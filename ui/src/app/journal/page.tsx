// E7 - Journal de pertinence : chaque Sollicitation (la voix de l'agent)
// se note d'un tap : pertinent / non pertinent. UI-only en M3 (grilling
// Q8) ; la table ratings est append-only, prête pour un canal Hermes en
// M5. Stats du critère de succès S1 (pertinence) + comptage proactif.

"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { apiFetch, apiPost } from "@/lib/api";
import { estAuthentifie } from "@/lib/auth";
import { dateCourte, nombreFr } from "@/lib/format";
import type { Journal } from "@/lib/types";

const TYPES_MOTS: Record<string, string> = {
  alerte_etat: "Alerte",
  retard: "Retard d'entretien",
  consigne_meteo: "Consigne météo",
  guidance: "Guidance saisonnière",
  recap: "Récap hebdo",
};

export default function JournalPage() {
  const router = useRouter();
  const [journal, setJournal] = useState<Journal | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);
  const [envoiId, setEnvoiId] = useState<number | null>(null);

  const recharger = useCallback(() => {
    apiFetch<Journal>("/solicitations")
      .then((corps) => {
        setJournal(corps);
        setChargement(false);
      })
      .catch((e: unknown) => {
        setErreur(e instanceof Error ? e.message : "Erreur inconnue");
        setChargement(false);
      });
  }, []);

  useEffect(() => {
    if (!estAuthentifie()) {
      router.replace("/connexion");
      return;
    }
    recharger();
  }, [recharger, router]);

  async function noter(id: number, pertinent: boolean) {
    setEnvoiId(id);
    setErreur(null);
    try {
      await apiPost(`/solicitations/${id}/rating`, { pertinent });
      // Refetch: la vérité vient du serveur (append-only), stats comprises.
      recharger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur inconnue");
    }
    setEnvoiId(null);
  }

  return (
    <main className="folio feuille-entre">
      <p className="tete-mono">
        <span>AgentJardinier · Folio</span>
        <span>Pertinence</span>
      </p>
      <div className="entete">
        <div className="entete" style={{ marginLeft: -8, marginTop: -8, gap: 12 }}>
          <a
            href="/boucle"
            className="retour"
            aria-label="Retour à la Boucle"
            style={{ borderColor: "var(--filet)" }}
          >
            ←
          </a>
        </div>
        <div>
          <h1>Journal</h1>
          <p className="compteur">
            {journal === null
              ? "…"
              : journal.stats.part_pertinents !== null
                ? `Pertinent : ${nombreFr(journal.stats.part_pertinents * 100)} % · ${journal.stats.notees} notée${journal.stats.notees > 1 ? "s" : ""} · ${journal.stats.proactives_ce_mois} ce mois`
                : `${journal.stats.proactives_ce_mois} Sollicitations ce mois · rien de noté`}
          </p>
        </div>
      </div>

      <FeuilleAttente chargement={chargement} erreur={erreur} />
      {journal !== null && (
        <div className="liste" style={{ marginTop: 12 }}>
          {journal.sollicitations.map((s) => (
            <article
              className="plaque"
              key={s.id}
              style={{ cursor: "default", gridTemplateColumns: "minmax(0, 1fr)" }}
            >
              <span className="texte">
                <p className="etat-ligne">
                  <span className="point" style={{ background: "var(--ocre-vif)" }} />
                  {TYPES_MOTS[s.type] ?? s.type}
                  {s.plante !== null && ` · ${s.plante}`} · {dateCourte(s.envoyee_le)}
                </p>
                <span className="annotation" style={{ display: "block" }}>
                  {s.texte}
                </span>
                <span className="notation">
                  <button
                    type="button"
                    className="bouton"
                    aria-pressed={s.notation?.pertinent === true}
                    onClick={() => void noter(s.id, true)}
                    disabled={envoiId === s.id}
                  >
                    Pertinent
                  </button>
                  <button
                    type="button"
                    className="bouton bouton--rouge"
                    aria-pressed={s.notation?.pertinent === false}
                    onClick={() => void noter(s.id, false)}
                    disabled={envoiId === s.id}
                  >
                    Non
                  </button>
                </span>
                {s.notation !== null && (
                  <p className="aide">
                    Noté {s.notation.pertinent ? "pertinent" : "non pertinent"}.
                  </p>
                )}
              </span>
            </article>
          ))}
          {journal.sollicitations.length === 0 && (
            <FeuilleAttente vide="Aucune Sollicitation poussée pour l'instant." />
          )}
        </div>
      )}
    </main>
  );
}
