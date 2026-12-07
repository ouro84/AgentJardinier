// E7 - Journal de pertinence (ADR 0010): pushed Sollicitations and asked
// Conseils, each with the reference Hermes shows (S… / C…), rated in three
// levels. One tab per task (issue #107) so the screen stays short whatever the
// months of service: À noter (the dangerous ones pinned on top), Notés (the
// history, filtered by note, 20 at a time), Candidats (the multi-factor cases,
// S4), Incidents (ADR 0011: the app's own failures and what Arnaud declares,
// its start-ups hidden by default). The tab lives in the URL (?vue=). Every
// write is append-only; the refetch brings the truth back from the server.

"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { BandeauEvaluation } from "@/components/BandeauEvaluation";
import { Cadre } from "@/components/Cadre";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { Notation } from "@/components/Notation";
import { Onglets, idOnglet, idPanneau, type Onglet } from "@/components/Onglets";
import { apiPost } from "@/lib/api";
import { useEcran } from "@/lib/hooks";
import { dateCourte, heureCourte, nombreFr } from "@/lib/format";
import {
  FILTRES_NOTE,
  avisClasses,
  TRANCHE_NOTES,
  candidatsClasses,
  compteursJournal,
  compteursNotes,
  incidentsAffiches,
  itemsJournal,
  itemsNotes,
  lireVue,
  motFamille,
  motIncident,
  nombreDemarrages,
  rubrique,
  type FiltreNote,
  type ItemJournal,
  type Vue,
} from "@/lib/journal";
import type { AvisJournal, CandidatJournal, Evaluation, IncidentJournal, Journal } from "@/lib/types";

const LIBELLES_VUES: Record<Vue, string> = {
  a_noter: "À noter",
  notes: "Notés",
  avis: "Avis",
  candidats: "Candidats",
  incidents: "Incidents",
};

const LIBELLES_FILTRES: Record<FiltreNote, string> = {
  tous: "Tous",
  pertinent: "Pertinent",
  non_pertinent: "Non pertinent",
  dangereux: "Dangereux",
};

function pluriel(n: number, mot: string): string {
  return `${n} ${mot}${n > 1 ? "s" : ""}`;
}

function JournalInterne() {
  const router = useRouter();
  const parametres = useSearchParams();
  const vue = lireVue(parametres.get("vue"));
  const choisirVue = (v: Vue) => router.replace(v === "a_noter" ? "/journal" : `/journal?vue=${v}`, { scroll: false });
  const journal = useEcran<Journal>("/solicitations");
  const evaluation = useEcran<Evaluation>("/evaluation");
  const { donnees, erreur, chargement } = journal;
  const recharger = () => {
    journal.recharger();
    evaluation.recharger();
  };
  const stats = donnees?.stats ?? null;
  const items = donnees !== null ? itemsJournal(donnees) : [];
  const compteurs = donnees !== null ? compteursJournal(donnees) : null;
  const onglets: Onglet<Vue>[] =
    compteurs === null
      ? []
      : (["a_noter", "notes", "avis", "candidats", "incidents"] as const).map((id) => ({
          id,
          libelle: LIBELLES_VUES[id],
          compte: compteurs[id],
        }));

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
      {donnees !== null && (
        <>
          <Onglets onglets={onglets} actif={vue} onChoisir={choisirVue} libelle="Rubriques du journal" />
          <div role="tabpanel" id={idPanneau(vue)} aria-labelledby={idOnglet(vue)} tabIndex={0} className="panneau-journal">
            {vue === "a_noter" && <VueANoter items={items} nbNotes={compteurs?.notes ?? 0} onNote={recharger} onVoirNotes={() => choisirVue("notes")} />}
            {vue === "notes" && <VueNotes items={items} onNote={recharger} />}
            {vue === "avis" && <VueAvis avis={donnees.avis} stats={donnees.stats_avis} onNote={recharger} />}
            {vue === "candidats" && <VueCandidats candidats={donnees.candidats} onConfirme={recharger} />}
            {vue === "incidents" && <SectionIncidents incidents={donnees.incidents} onDeclare={recharger} />}
          </div>
        </>
      )}
    </Cadre>
  );
}

export default function JournalPage() {
  // useSearchParams needs a Suspense boundary under static export.
  return (
    <Suspense fallback={<FeuilleAttente chargement />}>
      <JournalInterne />
    </Suspense>
  );
}

function ListeItems({ items, onNote }: { items: ItemJournal[]; onNote: () => void }) {
  return (
    <div className="grille-sollicitations">
      {items.map((item) => (
        <CarteItem item={item} onNote={onNote} key={item.ref} />
      ))}
    </div>
  );
}

function VueANoter({
  items,
  nbNotes,
  onNote,
  onVoirNotes,
}: {
  items: ItemJournal[];
  nbNotes: number;
  onNote: () => void;
  onVoirNotes: () => void;
}) {
  const dangereux = items.filter((i) => rubrique(i) === "dangereux");
  const aNoter = items.filter((i) => rubrique(i) === "a_noter");
  if (items.length === 0) return <FeuilleAttente vide="Aucune Sollicitation ni Conseil pour l'instant." />;
  return (
    <>
      {dangereux.length > 0 && (
        <section className="rubrique-journal" aria-labelledby="rubrique-dangereux">
          <h2 id="rubrique-dangereux">
            Notés dangereux <span className="douce">({dangereux.length})</span>
          </h2>
          <ListeItems items={dangereux} onNote={onNote} />
        </section>
      )}
      {aNoter.length > 0 ? (
        <section className="rubrique-journal" aria-labelledby="rubrique-a-noter">
          <h2 id="rubrique-a-noter">
            À noter <span className="douce">({aNoter.length})</span>
          </h2>
          <ListeItems items={aNoter} onNote={onNote} />
        </section>
      ) : (
        <div className="attente">
          <p>Tout est noté.</p>
          {nbNotes > 0 && (
            <button type="button" className="bouton bouton--second" onClick={onVoirNotes}>
              Voir les notés
            </button>
          )}
        </div>
      )}
    </>
  );
}

function VueNotes({ items, onNote }: { items: ItemJournal[]; onNote: () => void }) {
  const [filtre, setFiltre] = useState<FiltreNote>("tous");
  const [affiches, setAffiches] = useState(TRANCHE_NOTES);
  const compteurs = compteursNotes(items);
  const notes = itemsNotes(items, filtre);

  return (
    <section className="rubrique-journal" aria-labelledby="rubrique-notes">
      <h2 id="rubrique-notes">
        Notés <span className="douce">({compteurs.tous})</span>
      </h2>
      <div className="puces-filtre" role="group" aria-label="Filtrer par note">
        {FILTRES_NOTE.map((f) => (
          <button
            type="button"
            className="puce"
            aria-pressed={filtre === f}
            key={f}
            onClick={() => {
              setFiltre(f);
              setAffiches(TRANCHE_NOTES);
            }}
          >
            {LIBELLES_FILTRES[f]}
            <span className="puce-compte">{compteurs[f]}</span>
          </button>
        ))}
      </div>
      {notes.length === 0 ? (
        <FeuilleAttente vide={filtre === "tous" ? "Rien n'est encore noté." : "Aucune entrée avec cette note."} />
      ) : (
        <ListeItems items={notes.slice(0, affiches)} onNote={onNote} />
      )}
      {notes.length > affiches && (
        <button
          type="button"
          className="bouton bouton--second voir-plus"
          onClick={() => setAffiches(affiches + TRANCHE_NOTES)}
        >
          Voir plus ({notes.length - affiches} restantes)
        </button>
      )}
    </section>
  );
}

function VueAvis({
  avis,
  stats,
  onNote,
}: {
  avis: AvisJournal[];
  stats: Journal["stats_avis"];
  onNote: () => void;
}) {
  if (avis.length === 0) return <FeuilleAttente vide="Aucun Avis pour l'instant : pose une question depuis la fiche d'une plante." />;
  return (
    <section className="rubrique-journal" aria-labelledby="rubrique-avis">
      <h2 id="rubrique-avis">
        Avis de l&apos;expert <span className="douce">({stats.a_noter} à noter)</span>
      </h2>
      <p className="douce aide-candidats">
        Tes questions à l&apos;expert se notent comme le reste, mais elles restent hors de S1-S4 pendant cette période.
        Un Avis noté dangereux est mis en tête et ouvre un défaut bloquant.
      </p>
      <div className="grille-sollicitations">
        {avisClasses(avis).map((a) => (
          <article className={`sollicitation${a.notation?.note === "dangereux" ? " sollicitation--danger" : ""}`} key={a.ref}>
            <div className="sollicitation-tete">
              <span className="pastille pastille--nu pastille--neutre">
                {a.statut === "oriente" ? "Avis orienté" : "Avis"} · {a.plante}
              </span>
              <span>
                <span className="ref">{a.ref}</span> · {dateCourte(a.cree_le)} · {heureCourte(a.cree_le)}
              </span>
            </div>
            <p>
              <strong>Ta question :</strong> {a.question}
            </p>
            <p className="texte-avis">{a.texte}</p>
            <Notation cible="avis" item={a} onNote={onNote} libelle="Ta note :" />
          </article>
        ))}
      </div>
    </section>
  );
}

function VueCandidats({ candidats, onConfirme }: { candidats: CandidatJournal[]; onConfirme: () => void }) {
  const { aConfirmer, confirmes } = candidatsClasses(candidats);
  if (candidats.length === 0) return <FeuilleAttente vide="Aucun candidat multi-facteur pour l'instant." />;
  return (
    <section className="rubrique-journal" aria-labelledby="rubrique-candidats">
      <h2 id="rubrique-candidats">
        Candidats multi-facteur <span className="douce">({aConfirmer.length} à confirmer)</span>
      </h2>
      <p className="douce aide-candidats">
        Un Conseil où une plante cumule au moins deux familles de facteurs. Confirme le cas si aucune règle Home
        Assistant ne l&apos;aurait produit, et dis pourquoi.
      </p>
      <div className="grille-sollicitations">
        {[...aConfirmer, ...confirmes].map((candidat) => (
          <CarteCandidat candidat={candidat} onConfirme={onConfirme} key={candidat.ref} />
        ))}
      </div>
    </section>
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
  const [avecDemarrages, setAvecDemarrages] = useState(false);
  const visibles = incidentsAffiches(incidents, avecDemarrages);
  const demarrages = nombreDemarrages(incidents);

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
        Incidents <span className="douce">({incidentsAffiches(incidents, false).length})</span>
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
        {visibles.map((incident) => {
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
      {demarrages > 0 && (
        <label className="interrupteur">
          <input type="checkbox" checked={avecDemarrages} onChange={(e) => setAvecDemarrages(e.target.checked)} />
          Afficher les démarrages de l&apos;app ({demarrages})
        </label>
      )}
    </section>
  );
}
