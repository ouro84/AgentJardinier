// Avis de l'expert (issue #110, ADR 0012): a question about one plant, with
// an optional photo (taken live or attached), answered in three blocks. The thread (5 exchanges at
// most) lives on the server; this screen only holds its ids and closes it
// when left. The photo is shrunk here, sent once and never kept: the preview
// disappears as soon as the question is sent.

"use client";

import { useRef, useState } from "react";
import { Icone } from "./Icone";
import { apiPost } from "@/lib/api";
import { base64Seul, blocsAvis, messageErreurAvis, motCertitude, type EchangeAvis } from "@/lib/avis";
import { photoReduite } from "@/lib/photo";

interface EchangeAffiche {
  question: string;
  photoJointe: boolean;
  reponse: EchangeAvis;
}

const LONGUEUR_MAX = 1000;

function AvisTexte({ echange }: { echange: EchangeAffiche }) {
  const { reponse } = echange;
  const blocs = blocsAvis(reponse.texte);
  const certitude = motCertitude(reponse.certitude);
  return (
    <div className={reponse.statut === "oriente" ? "expert-avis expert-avis--alerte" : "expert-avis"}>
      {reponse.statut === "oriente" && (
        <p className="expert-etiquette">
          <Icone nom="warning" taille={18} /> Je ne donne pas d&apos;avis sur ce point
        </p>
      )}
      {echange.photoJointe && !reponse.photo_lue && reponse.statut === "avis" && (
        <p className="expert-etiquette">
          <Icone nom="info" taille={18} /> La photo n&apos;a pas pu être lue : cet avis s&apos;appuie sur ta question et la
          fiche.
        </p>
      )}
      {blocs.map((bloc, i) => (
        <div className="expert-bloc" key={`${bloc.titre ?? "texte"}-${i}`}>
          {bloc.titre !== null && <h3>{bloc.titre}</h3>}
          {bloc.lignes.map((ligne, j) => (
            <p key={j}>{ligne}</p>
          ))}
        </div>
      ))}
      {certitude !== null && reponse.statut === "avis" && <p className="expert-certitude">{certitude}</p>}
    </div>
  );
}

export function DemanderExpert({ plante, nom }: { plante: string; nom: string }) {
  const [fil, setFil] = useState<string | null>(null);
  const [echanges, setEchanges] = useState<EchangeAffiche[]>([]);
  const [question, setQuestion] = useState("");
  const [photo, setPhoto] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const fichier = useRef<HTMLInputElement>(null);
  const appareil = useRef<HTMLInputElement>(null);

  const restants = echanges.length === 0 ? 5 : echanges[echanges.length - 1].reponse.echanges_restants;
  const complet = restants <= 0;

  async function choisirPhoto(f: File | undefined) {
    if (f === undefined) return;
    setMessage(null);
    try {
      setPhoto(await photoReduite(f));
    } catch (e) {
      setMessage(messageErreurAvis(e));
    }
  }

  async function envoyer() {
    const texte = question.trim();
    if (texte === "" || envoi || complet) return;
    setEnvoi(true);
    setMessage(null);
    const jointe = photo !== null;
    try {
      const reponse = await apiPost<EchangeAvis>("/avis", {
        plante,
        question: texte,
        ...(fil !== null ? { fil } : {}),
        ...(photo !== null ? { image: base64Seul(photo), mime: "image/jpeg" } : {}),
      });
      setFil(reponse.fil);
      setEchanges((avant) => [...avant, { question: texte, photoJointe: jointe, reponse }]);
      setQuestion("");
      setPhoto(null); // the photo is gone from the screen once sent
    } catch (e) {
      setMessage(messageErreurAvis(e));
    } finally {
      setEnvoi(false);
    }
  }

  function nouveauFil() {
    setFil(null);
    setEchanges([]);
    setMessage(null);
  }

  return (
    <div className="expert">
      <section className="carte" aria-labelledby="titre-expert">
        <div className="carte-tete">
          <Icone nom="psychology" taille={24} />
          <h2 id="titre-expert">À propos de {nom}</h2>
        </div>
        <p className="expert-aide">
          Pose ta question sur {nom}, avec une photo si tu veux. L&apos;agent répond avec la fiche de l&apos;espèce, l&apos;historique
          de la plante et la photo. Un avis n&apos;est pas un diagnostic : l&apos;agent dit quand il ne tranche pas.
        </p>
      </section>

      {echanges.length > 0 && (
        <section className="expert-fil" aria-label="Échanges" aria-live="polite">
          {echanges.map((echange, i) => (
            <article className="expert-echange" key={echange.reponse.id}>
              <p className="expert-question">
                <span className="expert-qui">Toi</span>
                {echange.question}
                {echange.photoJointe && " (photo jointe)"}
              </p>
              <AvisTexte echange={echange} />
              {i === echanges.length - 1 && !complet && (
                <p className="expert-reste">
                  {restants} question{restants > 1 ? "s" : ""} possible{restants > 1 ? "s" : ""} dans ce fil
                </p>
              )}
            </article>
          ))}
        </section>
      )}

      {complet ? (
        <section className="carte">
          <p>Ce fil a atteint ses 5 échanges.</p>
          <button type="button" className="bouton" onClick={nouveauFil}>
            Ouvrir un nouveau fil
          </button>
        </section>
      ) : (
        <form
          className="carte expert-saisie"
          onSubmit={(e) => {
            e.preventDefault();
            void envoyer();
          }}
        >
          <div className="champ">
            <label className="etiquette" htmlFor="question-expert">
              Ta question
            </label>
            <textarea
              id="question-expert"
              rows={3}
              maxLength={LONGUEUR_MAX}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Des taches brunes sur les feuilles, c'est grave ?"
            />
          </div>
          <input
            ref={appareil}
            className="visuellement-cache"
            type="file"
            accept="image/*"
            capture="environment"
            aria-label="Prendre une photo"
            onChange={(e) => {
              void choisirPhoto(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <input
            ref={fichier}
            className="visuellement-cache"
            type="file"
            accept="image/*"
            aria-label="Joindre une photo"
            onChange={(e) => {
              void choisirPhoto(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          {photo !== null && (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="expert-apercu" src={photo} alt="Photo jointe à ta question" />
          )}
          <div className="expert-actions">
            <button type="button" className="bouton bouton--second" onClick={() => appareil.current?.click()}>
              <Icone nom="photo_camera" taille={20} />
              {photo === null ? "Prendre une photo" : "Reprendre une photo"}
            </button>
            <button type="button" className="bouton bouton--second" onClick={() => fichier.current?.click()}>
              <Icone nom="add" taille={20} />
              {photo === null ? "Joindre une photo" : "Choisir une autre photo"}
            </button>
            {photo !== null && (
              <button type="button" className="bouton bouton--second" onClick={() => setPhoto(null)}>
                Retirer la photo
              </button>
            )}
            <button type="submit" className="bouton" disabled={envoi || question.trim() === ""}>
              {envoi ? "L'expert regarde…" : "Envoyer"}
              {!envoi && <Icone nom="arrow_forward" taille={20} />}
            </button>
          </div>
          {message !== null && (
            <p className="erreur" role="alert">
              {message}
            </p>
          )}
        </form>
      )}
    </div>
  );
}
