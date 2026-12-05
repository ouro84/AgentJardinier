// E7 - Journal de pertinence (ADR 0010): pushed Sollicitations and asked
// Conseils, each with the reference Hermes shows (S… / C…), rated in three
// levels. Dangerous items come first, then the ones still to rate. The
// multi-factor candidates (S4) wait below for Arnaud's confirmation, then the
// Incidents (ADR 0011): the app's own failures and what Arnaud declares. Every
// write is append-only; the refetch brings the truth back from the server.

"use client";

import { useState } from "react";
import { BandeauEvaluation } from "@/components/BandeauEvaluation";
import { Cadre } from "@/components/Cadre";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Notation } from "@/components/Notation";
import { apiPost } from "@/lib/api";
import { useEcran } from "@/lib/hooks";
import { dateCourte, heureCourte, nombreFr } from "@/lib/format";
import { itemsJournal, motFamille, motIncident, rubrique, type ItemJournal, type Rubrique } from "@/lib/journal";
import type { CandidatJournal, Evaluation, IncidentJournal, Journal } from "@/lib/types";

const TITRES: Record<Rubrique, string> = {
  dangereux: "Notés dangereux",
  a_noter: "À noter",
  notee: "Notés",
};

function pluriel(n: number, mot: string): string {
  return `${n} ${mot}${n > 1 ? "s" : ""}`;
}

export default function JournalPage() {
  const journal = useEcran<Journal>("/solicitations");
  const evaluation = useEcran<Evaluation>("/evaluation");
  const { donnees, erreur, chargement } = journal;
  const recharger = () => {
    journal.recharger();
    evaluation.recharger();
  };
  const stats = donnees?.stats ?? null;
  const items = donnees !== null ? itemsJournal(donnees) : [];
  const rubriques = (["dangereux", "a_noter", "notee"] as const)
    .map((r) => ({ rubrique: r, items: items.filter((i) => rubrique(i) === r) }))
    .filter((groupe) => groupe.items.length > 0);

  return (
    <Cadre
      titre="Journal de pertinence"
      sousTitre={
        stats === null
          ? "Lecture du journal…"
          : `${pluriel(stats.notees, "notée")} · ${stats.a_noter} à noter · ${pluriel(stats.proactives_ce_mois, "poussée")} ce mois`
      }
      actions={
        stats !== null && stats.part_pertinents !== null ? (
          <span className="etat-cycle">
            <span>
              Pertinent : <b className="taux">{nombreFr(stats.part_pertinents * 100)} %</b>
            </span>
            <span>objectif ≥ 90 %</span>
            {stats.dangereux > 0 && <span className="alerte-danger">{pluriel(stats.dangereux, "dangereux")}</span>}
          </span>
        ) : undefined
      }
    >
      {evaluation.donnees !== null && <BandeauEvaluation evaluation={evaluation.donnees} />}
      <FeuilleAttente chargement={chargement} erreur={erreur} />
      {donnees !== null &&
        (items.length === 0 && donnees.candidats.length === 0 ? (
          <FeuilleAttente vide="Aucune Sollicitation ni Conseil à noter pour l'instant." />
        ) : (
          <>
            {rubriques.map((groupe) => (
              <section className="rubrique-journal" key={groupe.rubrique} aria-labelledby={`rubrique-${groupe.rubrique}`}>
                <h2 id={`rubrique-${groupe.rubrique}`}>
                  {TITRES[groupe.rubrique]} <span className="douce">({groupe.items.length})</span>
                </h2>
                <div className="grille-sollicitations">
                  {groupe.items.map((item) => (
                    <CarteItem item={item} onNote={recharger} key={item.ref} />
                  ))}
                </div>
              </section>
            ))}
            {donnees.candidats.length > 0 && (
              <section className="rubrique-journal" aria-labelledby="rubrique-candidats">
                <h2 id="rubrique-candidats">
                  Candidats multi-facteur <span className="douce">({donnees.candidats.length})</span>
                </h2>
                <p className="douce aide-candidats">
                  Un Conseil où une plante cumule au moins deux familles de facteurs. Confirme le cas si aucune règle
                  Home Assistant ne l&apos;aurait produit, et dis pourquoi.
                </p>
                <div className="grille-sollicitations">
                  {donnees.candidats.map((candidat) => (
                    <CarteCandidat candidat={candidat} onConfirme={recharger} key={candidat.ref} />
                  ))}
                </div>
              </section>
            )}
          </>
        ))}
      {donnees !== null && <SectionIncidents incidents={donnees.incidents} onDeclare={recharger} />}
    </Cadre>
  );
}

function CarteItem({ item, onNote }: { item: ItemJournal; onNote: () => void }) {
  return (
    <article className={`sollicitation${rubrique(item) === "dangereux" ? " sollicitation--danger" : ""}`}>
      <div className="sollicitation-tete">
        <span className={`pastille pastille--nu pastille--${item.teinte}`}>
          {item.etiquette}
          {item.plante !== null && ` · ${item.plante}`}
        </span>
        <span>
          <span className="ref">réf. {item.ref}</span> · {dateCourte(item.date)} · {heureCourte(item.date)}
        </span>
      </div>
      <p>« {item.texte} »</p>
      <Notation cible={item.cible} item={item} onNote={onNote} libelle="Ta note :" />
    </article>
  );
}

function CarteCandidat({ candidat, onConfirme }: { candidat: CandidatJournal; onConfirme: () => void }) {
  const [raison, setRaison] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [echec, setEchec] = useState(false);

  async function confirmer() {
    setEnvoi(true);
    setEchec(false);
    try {
      await apiPost("/cas-multifacteur", { conseil_id: candidat.id, raison: raison.trim() });
      onConfirme();
    } catch {
      setEchec(true);
    }
    setEnvoi(false);
  }

  return (
    <article className="sollicitation">
      <div className="sollicitation-tete">
        <span className="pastille pastille--nu pastille--neutre">
          {candidat.origine === "recap" ? "Conseil du récap" : "Conseil demandé"}
        </span>
        <span>
          <span className="ref">réf. {candidat.ref}</span> · {dateCourte(candidat.horodatage)}
        </span>
      </div>
      <ul className="familles-candidat">
        {Object.entries(candidat.familles).map(([plante, familles]) => (
          <li key={plante}>
            <strong>{plante}</strong>
            {familles.map((f) => (
              <span className="pastille pastille--nu pastille--terre" key={f}>
                {motFamille(f)}
              </span>
            ))}
          </li>
        ))}
      </ul>
      <p>« {candidat.texte} »</p>
      {candidat.cas !== null ? (
        <p className="cas-confirme">Cas confirmé : « {candidat.cas.raison} »</p>
      ) : (
        <form
          className="confirmation-cas"
          onSubmit={(evenement) => {
            evenement.preventDefault();
            void confirmer();
          }}
        >
          <label className="champ">
            <span className="etiquette">Pourquoi une règle Home Assistant ne l&apos;aurait pas produit ?</span>
            <textarea value={raison} onChange={(evenement) => setRaison(evenement.target.value)} />
          </label>
          {echec && <span className="douce">La confirmation n&apos;est pas partie. Réessaie.</span>}
          <button type="submit" className="bouton bouton--second" disabled={envoi || raison.trim() === ""}>
            Confirmer le cas
          </button>
        </form>
      )}
    </article>
  );
}

function SectionIncidents({ incidents, onDeclare }: { incidents: IncidentJournal[]; onDeclare: () => void }) {
  const [detail, setDetail] = useState("");
  const [jour, setJour] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [echec, setEchec] = useState(false);

  async function declarer() {
    setEnvoi(true);
    setEchec(false);
    try {
      await apiPost("/incidents", { detail: detail.trim(), survenu_le: jour === "" ? null : jour });
      setDetail("");
      setJour("");
      onDeclare();
    } catch {
      setEchec(true);
    }
    setEnvoi(false);
  }

  return (
    <section className="rubrique-journal" aria-labelledby="rubrique-incidents">
      <h2 id="rubrique-incidents">
        Incidents <span className="douce">({incidents.length})</span>
      </h2>
      <p className="douce aide-candidats">
        Les pannes de l&apos;app se notent seules (cycle HA, cascade LLM, réveil Hermes, démarrage). Déclare ici ce
        qu&apos;elle ne voit pas : récap jamais reçu, Telegram muet, réponse inventée.
      </p>
      <div className="grille-sollicitations">
        <article className="sollicitation">
          <form
            className="confirmation-cas"
            onSubmit={(evenement) => {
              evenement.preventDefault();
              void declarer();
            }}
          >
            <label className="champ">
              <span className="etiquette">Ce qui s&apos;est passé</span>
              <textarea maxLength={500} value={detail} onChange={(evenement) => setDetail(evenement.target.value)} />
            </label>
            <label className="champ">
              <span className="etiquette">Survenu le (vide : maintenant)</span>
              <input type="date" value={jour} onChange={(evenement) => setJour(evenement.target.value)} />
            </label>
            {echec && <span className="douce">La déclaration n&apos;est pas partie. Réessaie.</span>}
            <button type="submit" className="bouton bouton--second" disabled={envoi || detail.trim() === ""}>
              Déclarer l&apos;incident
            </button>
          </form>
        </article>
        {incidents.map((incident) => {
          const { mot, teinte } = motIncident(incident.type);
          return (
            <article className="sollicitation" key={incident.id}>
              <div className="sollicitation-tete">
                <span className={`pastille pastille--nu pastille--${teinte}`}>{mot}</span>
                <span>
                  {dateCourte(incident.survenu_le)} · {heureCourte(incident.survenu_le)}
                </span>
              </div>
              <p>{incident.detail}</p>
            </article>
          );
        })}
      </div>
    </section>
  );
}
