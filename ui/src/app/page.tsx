// Tableau de bord - the new home (DA v3 grilling, 2026-11-28; Stitch
// "Tableau de bord & calendrier botanique"). Three signals at a glance
// (priority care, next watering, seasonal guidance), the week's calendar
// from GET /calendar, the latest Déclarations, the climate per room and the
// latest Sollicitation, rated in one tap. Everything shown comes from the
// API; nothing pushes.

"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { Cadre } from "@/components/Cadre";
import { Icone } from "@/components/Icone";
import { Notation } from "@/components/Notation";
import { ClimatPieces } from "@/components/ClimatPieces";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { FeuilleDeclaration, ICONES_SOIN, Toast } from "@/components/FeuilleDeclaration";
import { useEcran } from "@/lib/hooks";
import { cleJour, ilYAgoPourDeclaration, jourRelatif, jourSemaine, moisAnnee, nombreFr } from "@/lib/format";
import { etatPlante, familleSoin, MOTS_ACTIONS, SAISONS } from "@/lib/etat";
import { motDeclaration, motSollicitation } from "@/lib/mots";
import type { Activite, Calendrier, EcheanceCalendrier, Inventaire, Journal } from "@/lib/types";

function lienPlante(id: string): string {
  return `/plante?id=${encodeURIComponent(id)}`;
}

export default function TableauDeBordPage() {
  const inventaire = useEcran<Inventaire>("/inventory");
  const calendrier = useEcran<Calendrier>("/calendar");
  const activite = useEcran<Activite>("/activity");
  const journal = useEcran<Journal>("/solicitations");
  const [declarer, setDeclarer] = useState(false);
  const [retour, setRetour] = useState<string | null>(null);
  const finRetour = useCallback(() => setRetour(null), []);

  const inv = inventaire.donnees;
  const cal = calendrier.donnees;
  const erreur = inventaire.erreur ?? calendrier.erreur;
  const saison = cal !== null ? SAISONS[cal.saison] : undefined;

  return (
    <Cadre
      titre="Tableau de bord"
      sousTitre={
        inv === null ? (
          erreur !== null ? "Boucle injoignable" : "Lecture de la Boucle…"
        ) : (
          <>
            {saison !== undefined && <span>{saison.titre}</span>}
            {saison !== undefined && <span aria-hidden="true">·</span>}
            <span>
              {inv.compteurs.plantes} plantes · {inv.compteurs.hors_zone} hors zone
            </span>
          </>
        )
      }
      actions={
        <button
          type="button"
          className="bouton"
          onClick={() => setDeclarer(true)}
          disabled={inv === null}
          aria-label="Déclarer un soin"
        >
          <Icone nom="water_drop" taille={20} />
          <span className="libelle-long">Déclarer un soin</span>
        </button>
      }
    >
      {erreur !== null && <FeuilleAttente erreur={erreur} />}
      {erreur === null && (inv === null || cal === null) && <FeuilleAttente chargement />}

      {inv !== null && cal !== null && (
        <>
          <Signaux inventaire={inv} calendrier={cal} />

          <div className="grille-principale">
            <div>
              <section className="carte" aria-labelledby="titre-semaine">
                <div className="carte-tete">
                  <Icone nom="calendar_month" taille={24} />
                  <h2 id="titre-semaine">Calendrier de la semaine</h2>
                  <span className="meta">{moisAnnee(cal.debut, cal.jours[cal.jours.length - 1]?.date)}</span>
                </div>
                <Semaine calendrier={cal} />
                <Guidance calendrier={cal} />
              </section>

              <section className="carte" aria-labelledby="titre-declarations">
                <div className="carte-tete">
                  <Icone nom="history" taille={24} />
                  <h2 id="titre-declarations">Dernières Déclarations</h2>
                  <Link href="/boucle" className="lien-action">
                    Activité
                    <Icone nom="chevron_right" taille={18} />
                  </Link>
                </div>
                <DernieresDeclarations activite={activite.donnees} inventaire={inv} />
              </section>
            </div>

            <div>
              <section className="carte" aria-labelledby="titre-climat">
                <div className="carte-tete">
                  <Icone nom="thermostat" taille={24} />
                  <h2 id="titre-climat">Climat par pièce</h2>
                </div>
                <ClimatPieces inventaire={inv} />
              </section>

              <section className="carte" aria-labelledby="titre-sollicitation">
                <div className="carte-tete">
                  <Icone nom="forum" taille={24} />
                  <h2 id="titre-sollicitation">Dernière Sollicitation</h2>
                </div>
                {journal.donnees === null ? (
                  <FeuilleAttente chargement={journal.chargement} erreur={journal.erreur} />
                ) : journal.donnees.sollicitations.length === 0 ? (
                  <FeuilleAttente vide="Aucune Sollicitation poussée sur Hermes pour l'instant." />
                ) : (
                  <DerniereSollicitation journal={journal.donnees} onNote={journal.recharger} />
                )}
              </section>
            </div>
          </div>
        </>
      )}

      {declarer && inv !== null && (
        <FeuilleDeclaration
          plantes={inv.plants.map((p) => ({ id: p.id, nom: p.nom }))}
          onClose={() => setDeclarer(false)}
          onValide={(type, nom) => {
            setDeclarer(false);
            setRetour(`${motDeclaration(type)} déclaré · ${nom}`);
            inventaire.recharger();
            calendrier.recharger();
            activite.recharger();
          }}
        />
      )}
      {retour !== null && <Toast message={retour} onFin={finRetour} />}
    </Cadre>
  );
}

function Signaux({ inventaire, calendrier }: { inventaire: Inventaire; calendrier: Calendrier }) {
  const aujourdhui = calendrier.jours[0];
  const retard = aujourdhui?.echeances.find((e) => e.en_retard);
  const horsZone = inventaire.plants.find((p) => p.etats.ids.length > 0);
  const prochain = (() => {
    for (const jour of calendrier.jours) {
      const e = jour.echeances.find((x) => x.type === "arrosage" && !x.en_retard);
      if (e !== undefined) return { jour: jour.date, echeance: e };
    }
    return null;
  })();
  const saison = SAISONS[calendrier.saison];
  const fenetre = calendrier.fenetres[0];

  const prioritaire = (() => {
    if (retard !== undefined) {
      return {
        href: lienPlante(retard.plante_id),
        titre: `${motDeclaration(retard.type)} · ${retard.plante}`,
        detail: `En retard de ${retard.jours_retard} j sur le rythme de saison.`,
        icone: "warning" as const,
        ton: "icone--rouge",
      };
    }
    if (horsZone !== undefined) {
      const piece = inventaire.pieces.find((p) => p.entity_id === horsZone.piece);
      const mesure =
        piece !== undefined && piece.measures.humidity !== null
          ? ` · ${piece.label} ${nombreFr(piece.measures.humidity)} % HR`
          : "";
      return {
        href: lienPlante(horsZone.id),
        titre: `${horsZone.nom} · ${etatPlante(horsZone).libelle.toLowerCase()}`,
        detail: `Hors zone${mesure}.`,
        icone: "warning" as const,
        ton: "icone--ambre",
      };
    }
    if (inventaire.plants.length === 0) {
      return {
        href: "/nouvelle",
        titre: "Aucune plante suivie",
        detail: "Ajoute une première plante à l'Inventaire.",
        icone: "add" as const,
        ton: "icone--ok",
      };
    }
    return {
      href: "/inventaire",
      titre: "Rien d'urgent",
      detail: "Toutes les plantes sont dans la zone, aucun soin en retard.",
      icone: "check_circle" as const,
      ton: "icone--ok",
    };
  })();

  const plante = prochain !== null ? inventaire.plants.find((p) => p.id === prochain.echeance.plante_id) : undefined;
  const dernier = plante?.declarations["arrosage"]?.date ?? null;

  return (
    <div className="rangee-cartes">
      <Link href={prioritaire.href} className="carte-signal">
        <span className="libelle">Soin prioritaire</span>
        <Icone nom={prioritaire.icone} taille={24} className={prioritaire.ton} />
        <strong>{prioritaire.titre}</strong>
        <span className="detail">{prioritaire.detail}</span>
      </Link>

      {prochain !== null ? (
        <Link href={lienPlante(prochain.echeance.plante_id)} className="carte-signal">
          <span className="libelle">Arrosage à venir</span>
          <Icone nom="water_drop" taille={24} className="icone--bleu" />
          <strong>
            {prochain.echeance.plante} ({jourRelatif(prochain.jour)})
          </strong>
          <span className="detail">
            {dernier !== null ? `Dernier arrosage ${ilYAgoPourDeclaration(dernier) ?? ""}.` : "Selon le rythme de saison."}
          </span>
        </Link>
      ) : (
        <div className="carte-signal">
          <span className="libelle">Arrosage à venir</span>
          <Icone nom="water_drop" taille={24} className="icone--bleu" />
          <strong>Aucun sur 7 jours</strong>
          <span className="detail">Les échéances partent des Déclarations d&apos;arrosage.</span>
        </div>
      )}

      <a href="#titre-semaine" className="carte-signal">
        <span className="libelle">Guidance saisonnière</span>
        <Icone nom="eco" taille={24} className="icone--terre" />
        <strong>{saison?.titre ?? calendrier.saison}</strong>
        <span className="detail">
          {fenetre !== undefined
            ? `Fenêtre de ${(MOTS_ACTIONS[fenetre.action] ?? fenetre.action).toLowerCase()} ouverte : ${fenetre.plantes.map((p) => p.nom).join(", ")}.`
            : saison?.detail}
        </span>
      </a>
    </div>
  );
}

function Echeance({ echeance }: { echeance: EcheanceCalendrier }) {
  const classe = echeance.en_retard ? "echeance--retard" : `echeance--${echeance.type}`;
  return (
    <Link href={lienPlante(echeance.plante_id)} className={`echeance ${classe}`}>
      <Icone nom={ICONES_SOIN[echeance.type] ?? "water_drop"} taille={15} />
      <span>
        <span className="type-echeance">{motDeclaration(echeance.type)} </span>
        {echeance.plante}
        {echeance.en_retard && ` · +${echeance.jours_retard} j`}
      </span>
    </Link>
  );
}

function Semaine({ calendrier }: { calendrier: Calendrier }) {
  const aujourdhui = cleJour();
  return (
    <ol className="semaine" aria-label="Échéances des sept prochains jours">
      {calendrier.jours.map((jour) => {
        const { nom, numero } = jourSemaine(jour.date);
        const estAujourdhui = jour.date === aujourdhui;
        return (
          <li key={jour.date} className={`jour${estAujourdhui ? " jour--aujourdhui" : ""}`}>
            <span className="jour-date">
              <span>{estAujourdhui ? "Auj." : nom}</span>
              <b>{numero}</b>
            </span>
            <span className="jour-echeances">
              {jour.echeances.length === 0 ? (
                <span className="jour-vide">Rien de prévu</span>
              ) : (
                jour.echeances.map((e) => <Echeance key={`${e.plante_id}-${e.type}`} echeance={e} />)
              )}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function Guidance({ calendrier }: { calendrier: Calendrier }) {
  const saison = SAISONS[calendrier.saison];
  if (calendrier.fenetres.length === 0 && calendrier.notes.length === 0 && saison === undefined) return null;
  return (
    <div className="guidance">
      <h3>
        <Icone nom="eco" taille={20} />
        Guidance saisonnière · {saison?.titre ?? calendrier.saison}
      </h3>
      {saison !== undefined && <p>{saison.detail}</p>}
      {calendrier.notes.map((n) => (
        <p key={n.plante_id}>
          <b>{n.plante}</b> — {n.texte}
          {n.fragile && <span className="douce"> (repère à confirmer)</span>}
        </p>
      ))}
      {calendrier.fenetres.length > 1 && (
        <div className="fenetres">
          {calendrier.fenetres.slice(1).map((f) => (
            <span key={f.action} className="pastille pastille--terre">
              {MOTS_ACTIONS[f.action] ?? f.action} : {f.plantes.map((p) => p.nom).join(", ")}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function DernieresDeclarations({ activite, inventaire }: { activite: Activite | null; inventaire: Inventaire }) {
  if (activite === null) return <FeuilleAttente chargement />;
  const declarations = activite.entrees.filter((e) => e.type === "declaration").slice(0, 4);
  if (declarations.length === 0) return <FeuilleAttente vide="Aucune Déclaration pour l'instant." />;
  return (
    <ul className="entrees">
      {declarations.map((d, i) => {
        const famille = familleSoin(d.label);
        const plante = inventaire.plants.find((p) => p.nom === d.plante || p.id === d.plante);
        return (
          <li className="entree" key={`${d.date}-${i}`}>
            <span className={`rond rond--${famille}`}>
              <Icone nom={ICONES_SOIN[d.label] ?? "check"} taille={20} />
            </span>
            <span className="texte">
              <strong>
                {motDeclaration(d.label)}
                {d.plante !== null && (
                  <>
                    {" · "}
                    {plante !== undefined ? <Link href={lienPlante(plante.id)}>{plante.nom}</Link> : d.plante}
                  </>
                )}
              </strong>
              <span>{d.texte !== null ? `« ${d.texte} »` : "Sans note"}</span>
            </span>
            <span className="quand">{ilYAgoPourDeclaration(d.date)}</span>
          </li>
        );
      })}
    </ul>
  );
}

function DerniereSollicitation({ journal, onNote }: { journal: Journal; onNote: () => void }) {
  const s = journal.sollicitations[0];
  if (s === undefined) return null;
  return (
    <>
      <p className="douce" style={{ fontSize: 13, marginBottom: 8 }}>
        {motSollicitation(s.type)}
        {s.plante !== null && ` · ${s.plante}`} · {ilYAgoPourDeclaration(s.envoyee_le)}
      </p>
      <p className="parole">« {s.texte} »</p>
      <Notation cible="sollicitation" item={s} onNote={onNote} />
    </>
  );
}
