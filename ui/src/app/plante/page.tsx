// E3 - Fiche plante (Stitch "Fiche plante · déclaration" / "observatoire"):
// identity header, Déclaration express tiles (E5, the signature gesture),
// the agent's latest Conseil, the latest Sollicitation about this plant
// rated in one tap (the Sollicitation stays the rated unit), the room's
// climate gauged against the resolved thresholds, the merged history and
// the Inventaire requirements with their inheritance mark.

"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Cadre } from "@/components/Cadre";
import { Icone } from "@/components/Icone";
import { BoutonRegenerer } from "@/components/BoutonRegenerer";
import { Illustration } from "@/components/Miniature";
import { Notation } from "@/components/Notation";
import { FeuilleAttente } from "@/components/FeuilleAttente";
import { FeuilleDeclaration, FeuilleMouvement, ICONES_SOIN, Toast } from "@/components/FeuilleDeclaration";
import { apiPost } from "@/lib/api";
import { useEcran } from "@/lib/hooks";
import { dateAcquisitionFr, dateFrancaise, ilYAgoPourDeclaration, nombreFr, hoteUrl } from "@/lib/format";
import { etatPlante, familleSoin, TYPES_DECLARATION } from "@/lib/etat";
import { majuscule, motDeclaration, motEnregistrement, motMatiere, motSollicitation } from "@/lib/mots";
import type { Fiche, Inventaire, Journal, Piece, Plante } from "@/lib/types";

const SOURCE_MOTS: Record<string, string> = {
  plante: "réglé pour la plante",
  espece: "fiche de l'espèce",
  piece: "hérité de la pièce",
  defaut: "valeur par défaut",
};

function FicheInterne() {
  const parametres = useSearchParams();
  const id = parametres.get("id") ?? "";
  const fiche = useEcran<Fiche>(id === "" ? null : `/inventory/plants/${encodeURIComponent(id)}`);
  const inventaire = useEcran<Inventaire>("/inventory");
  const journal = useEcran<Journal>("/solicitations");
  const [typeDeclare, setTypeDeclare] = useState<string | null>(null);
  // M6 (ADR 0014): the rentrée / sortie sheet, apart from the five care tiles.
  const [mouvement, setMouvement] = useState<"rentree" | "sortie" | null>(null);
  // Confirmation after the E4 form (impeccable adapt): the marker sets the
  // first toast, then is dropped so a reload does not repeat it.
  const [retour, setRetour] = useState<string | null>(() => motEnregistrement(parametres.get("enregistre")));
  const finRetour = useCallback(() => setRetour(null), []);
  const router = useRouter();
  const enregistre = parametres.get("enregistre");
  // Opened from the Plan (`de=plan`): back goes to that plan, the menu keeps Plan lit.
  const dePlan = parametres.get("de") === "plan";
  const lienPlan = `/plan?plan=${parametres.get("plan") === "exterieur" ? "exterieur" : "interieur"}`;

  useEffect(() => {
    if (motEnregistrement(enregistre) !== null) router.replace(`/plante?id=${encodeURIComponent(id)}`);
  }, [enregistre, id, router]);

  const plante = fiche.donnees?.plante ?? null;
  const piece = plante !== null ? (inventaire.donnees?.pieces.find((p) => p.entity_id === plante.piece) ?? null) : null;
  const zoneExterieure =
    plante?.zone != null ? (piece?.zones.find((z) => z.id === plante.zone) ?? null) : null;
  const libellePiece = piece?.label ?? plante?.piece ?? "";
  const etat = plante !== null ? etatPlante(plante) : null;
  const sollicitation =
    plante !== null
      ? (journal.donnees?.sollicitations.find((s) => s.plante === plante.nom || s.plante === plante.id) ?? null)
      : null;

  return (
    <Cadre
      titre={plante?.nom ?? (id === "" ? "Aucune plante" : "Fiche plante")}
      retour={dePlan ? { href: lienPlan, libelle: "Retour au Plan" } : { href: "/inventaire", libelle: "Retour à l'Inventaire" }}
      section={dePlan ? "/plan" : undefined}
      fil={[
        dePlan ? { href: lienPlan, libelle: "Plan" } : { href: "/inventaire", libelle: "Inventaire" },
        ...(plante !== null ? [{ libelle: libellePiece }, { libelle: plante.nom }] : []),
      ]}
      actions={
        plante !== null ? (
          <>
            <Link
              href={`/modifier?id=${encodeURIComponent(plante.id)}`}
              className="bouton bouton--second"
              aria-label={`Modifier ${plante.nom}`}
            >
              <Icone nom="edit" taille={20} />
              <span className="libelle-long">Modifier</span>
            </Link>
            <Link
              href={`/expert?id=${encodeURIComponent(plante.id)}`}
              className="bouton bouton--second"
              aria-label={`Demander à l'expert au sujet de ${plante.nom}`}
            >
              <Icone nom="psychology" taille={20} />
              <span className="libelle-long">Demander à l&apos;expert</span>
            </Link>
            <button
              type="button"
              className="bouton seulement-desktop"
              onClick={() => setTypeDeclare("arrosage")}
            >
              <Icone nom="add" taille={20} />
              Nouvelle Déclaration
            </button>
          </>
        ) : undefined
      }
    >
      {id === "" && <FeuilleAttente vide="Aucune plante demandée : choisis-la dans l'Inventaire." />}
      <FeuilleAttente chargement={fiche.chargement} erreur={fiche.erreur} />

      {plante !== null && etat !== null && (
        <>
          <section className="carte tete-fiche" aria-label="Identité">
            <Illustration espece={plante.espece} feuille={etat.feuille} illustration={plante.illustration} />
            <div style={{ minWidth: 0 }}>
              <div className="pastilles">
                <span className={`pastille pastille--${etat.teinte}`}>{etat.libelle}</span>
                {plante.retards.map((r) => (
                  <span key={r.type} className="pastille pastille--retard">
                    {motDeclaration(r.type)} en retard · {r.jours_retard} j
                  </span>
                ))}
                {plante.a_documenter && <span className="pastille pastille--neutre">Espèce à documenter</span>}
              </div>
              <h2 className="espece" style={{ color: "var(--primaire)" }}>
                {plante.espece}
              </h2>
              {plante.illustration.cle !== "" && <BoutonRegenerer cle={plante.illustration.cle} />}
              <p className="meta">
                {[
                  libellePiece,
                  zoneExterieure?.label ?? plante.zone,
                  plante.emplacement,
                  plante.pot !== null
                    ? `pot ${plante.pot}${plante.pot_matiere !== null ? ` ${motMatiere(plante.pot_matiere)}` : ""}`
                    : null,
                ]
                  .filter((x) => x !== null && x !== "")
                  .join(" · ")}
              </p>
            </div>
          </section>

          <div className="grille-fiche">
            <div>
              <section className="carte ordre-1" aria-labelledby="titre-declarer">
                <div className="carte-tete">
                  <Icone nom="water_drop" taille={24} />
                  <h2 id="titre-declarer">Déclaration express</h2>
                  <span className="meta seulement-desktop" style={{ fontFamily: "var(--f-texte)" }}>
                    Alimente la Boucle
                  </span>
                </div>
                {plante.arrosage_repousse !== null && (
                  <p className="douce" style={{ fontSize: 13, marginBottom: 12 }}>
                    Arrosage repoussé :{" "}
                    {plante.arrosage_repousse.raison === "prevue" ? "de la pluie est prévue" : "il a plu récemment"}
                  </p>
                )}
                <div className="soins">
                  {TYPES_DECLARATION.map((type) => {
                    const derniere = plante.declarations[type] ?? null;
                    return (
                      <button type="button" className="soin" key={type} onClick={() => setTypeDeclare(type)}>
                        <span className={`rond rond--${familleSoin(type)}`}>
                          <Icone nom={ICONES_SOIN[type] ?? "check"} taille={20} />
                        </span>
                        <span>
                          <b>{motDeclaration(type)}</b>
                          <span>
                            {derniere === null ? "Jamais déclaré" : majuscule(ilYAgoPourDeclaration(derniere.date) ?? "")}
                          </span>
                        </span>
                      </button>
                    );
                  })}
                  {plante.zone !== null ? (
                    <button type="button" className="soin" onClick={() => setMouvement("rentree")}>
                      <span className="rond rond--arrosage">
                        <Icone nom={ICONES_SOIN.rentree ?? "check"} taille={20} />
                      </span>
                      <span>
                        <b>{motDeclaration("rentree")}</b>
                        <span>{plante.piece_hiver !== null ? `Pièce d'hiver prévue` : "Choisir la pièce"}</span>
                      </span>
                    </button>
                  ) : (
                    inventaire.donnees?.pieces.some((p) => p.exterieure) === true &&
                    plante.mode !== "pleine_terre" && (
                      <button type="button" className="soin" onClick={() => setMouvement("sortie")}>
                        <span className="rond rond--arrosage">
                          <Icone nom={ICONES_SOIN.sortie ?? "check"} taille={20} />
                        </span>
                        <span>
                          <b>{motDeclaration("sortie")}</b>
                          <span>Choisir la zone</span>
                        </span>
                      </button>
                    )
                  )}
                </div>
              </section>

              <section className="carte ordre-5" aria-labelledby="titre-historique">
                <div className="carte-tete">
                  <Icone nom="history" taille={24} />
                  <h2 id="titre-historique">Historique d&apos;entretien</h2>
                  
                </div>
                <Historique fiche={fiche.donnees} />
              </section>

              <section className="carte ordre-6" aria-labelledby="titre-exigences">
                <div className="carte-tete">
                  <Icone nom="info" taille={24} />
                  <h2 id="titre-exigences">Identité & exigences</h2>
                </div>
                <Exigences
                  plante={plante}
                  piece={libellePiece}
                  onRefuse={() => {
                    setRetour("Fiche refusée · l'agent la reprend");
                    fiche.recharger();
                  }}
                />
              </section>
            </div>

            <div>
              <section className="carte carte-conseil ordre-2" aria-labelledby="titre-conseil">
                <div className="conseil-tete">
                  <span className="rond">
                    <Icone nom="psychology" taille={22} />
                  </span>
                  <span className="texte">
                    <h2 id="titre-conseil">Dernier Conseil</h2>
                    <span>
                      {plante.conseil !== null
                        ? `Formulé le ${dateFrancaise(plante.conseil.horodatage)} (${ilYAgoPourDeclaration(plante.conseil.horodatage) ?? ""})`
                        : "L'agent n'a pas encore conseillé cette plante"}
                    </span>
                  </span>
                </div>
                {plante.conseil !== null ? (
                  <p className="parole">« {plante.conseil.texte} »</p>
                ) : (
                  <FeuilleAttente vide="Demande-le sur Hermes : le Conseil apparaîtra ici." />
                )}
                {sollicitation !== null && (
                  <div style={{ marginTop: 18, paddingTop: 14, borderTop: "1px solid var(--bord)" }}>
                    <p className="douce" style={{ fontSize: 13, marginBottom: 8 }}>
                      Dernière Sollicitation · {motSollicitation(sollicitation.type)} ·{" "}
                      {ilYAgoPourDeclaration(sollicitation.envoyee_le)}
                    </p>
                    <p className="parole" style={{ fontSize: 14 }}>
                      « {sollicitation.texte} »
                    </p>
                    <Notation cible="sollicitation" item={sollicitation} onNote={journal.recharger} />
                  </div>
                )}
              </section>

              <section className="carte ordre-3" aria-labelledby="titre-climat">
                <div className="carte-tete">
                  <Icone nom="thermostat" taille={24} />
                  <h2 id="titre-climat">Climat de la pièce</h2>
                  <span className="meta">{libellePiece}</span>
                </div>
                <Jauges plante={plante} piece={piece} meteo={inventaire.donnees?.meteo ?? null} />
                {plante.previsions.length > 0 && (
                  <ul className="douce" style={{ fontSize: 13, marginTop: 12, paddingLeft: 18 }}>
                    {plante.previsions.map((p) => (
                      <li key={p.id}>
                        {majuscule(p.label)}
                        {p.valeur !== null &&
                          ` · ${nombreFr(p.valeur)} ${p.id === "vent_fort" ? "km/h" : "°C"}`}
                        {p.seuil !== null && ` (seuil ${nombreFr(p.seuil)} ${p.id === "vent_fort" ? "km/h" : "°C"})`}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          </div>
        </>
      )}

      {typeDeclare !== null && plante !== null && (
        <FeuilleDeclaration
          plantes={[{ id: plante.id, nom: plante.nom }]}
          planteId={plante.id}
          type={typeDeclare}
          onClose={() => setTypeDeclare(null)}
          onValide={(type) => {
            setTypeDeclare(null);
            setRetour(`${motDeclaration(type)} déclaré · ${plante.nom}`);
            fiche.recharger();
          }}
        />
      )}
      {mouvement !== null && plante !== null && (
        <FeuilleMouvement
          plante={plante}
          pieces={inventaire.donnees?.pieces ?? []}
          type={mouvement}
          onClose={() => setMouvement(null)}
          onValide={(type) => {
            setMouvement(null);
            setRetour(`${motDeclaration(type)} déclarée · ${plante.nom}`);
            fiche.recharger();
            inventaire.recharger();
          }}
        />
      )}
      {retour !== null && <Toast message={retour} onFin={finRetour} />}
    </Cadre>
  );
}

function Historique({ fiche: brute }: { fiche: Fiche | null }) {
  if (brute === null) return null;
  // The Conseil lives in its own card beside: the historique holds the
  // Déclarations (Arnaud's gestures) only.
  const fiche = { ...brute, historique: brute.historique.filter((e) => e.type === "declaration") };
  if (fiche.historique.length === 0) return <FeuilleAttente vide="Rien encore dans l'historique." />;
  return (
    <>
      <table className="tableau-hist seulement-desktop">
        <thead>
          <tr>
            <th scope="col">Type</th>
            <th scope="col">Date</th>
            <th scope="col">Note</th>
          </tr>
        </thead>
        <tbody>
          {fiche.historique.map((e, i) =>
            e.type === "declaration" ? (
              <tr key={`${e.date}-${i}`}>
                <td>
                  <span className="type">
                    <Icone
                      nom={ICONES_SOIN[e.declaration_type ?? ""] ?? "check"}
                      taille={18}
                      className={familleSoin(e.declaration_type ?? "") === "arrosage" ? "icone--bleu" : familleSoin(e.declaration_type ?? "") === "engrais" ? "icone--ambre" : "icone--terre"}
                    />
                    {motDeclaration(e.declaration_type ?? "")}
                  </span>
                </td>
                <td className="douce" style={{ whiteSpace: "nowrap" }}>
                  {dateFrancaise(e.date)} ({ilYAgoPourDeclaration(e.date)})
                </td>
                <td className="note">{e.note !== null ? `« ${e.note} »` : "—"}</td>
              </tr>
            ) : (
              <tr key={`${e.date}-${i}`} className="conseil-ligne">
                <td>
                  <span className="type" style={{ fontStyle: "normal", color: "var(--primaire)" }}>
                    <Icone nom="psychology" taille={18} />
                    Conseil
                  </span>
                </td>
                <td style={{ whiteSpace: "nowrap" }}>{dateFrancaise(e.date)}</td>
                <td>{e.texte}</td>
              </tr>
            ),
          )}
        </tbody>
      </table>
      <ul className="historique-mobile seulement-mobile">
        {fiche.historique.map((e, i) => (
          <li key={`${e.date}-${i}`}>
            <span className={`rond rond--${e.type === "conseil" ? "agent" : familleSoin(e.declaration_type ?? "")}`} style={{ width: 34, height: 34, borderRadius: 999, display: "grid", placeItems: "center", flex: "none" }}>
              <Icone nom={e.type === "conseil" ? "psychology" : (ICONES_SOIN[e.declaration_type ?? ""] ?? "check")} taille={18} />
            </span>
            <span className="texte">
              <strong>
                {e.type === "conseil" ? "Conseil" : motDeclaration(e.declaration_type ?? "")} · {dateFrancaise(e.date)}
              </strong>
              {e.type === "conseil" ? (
                <span className="conseil-texte">{e.texte}</span>
              ) : (
                e.note !== null && <span>« {e.note} »</span>
              )}
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}

function ton(valeur: number, min: number, max: number, bas: string, haut: string): string {
  if (valeur < min) return bas;
  if (valeur > max) return haut;
  return "ton-ok";
}

function Jauge({
  libelle,
  valeur,
  unite,
  min,
  max,
  echelle,
  tonBas,
  tonHaut,
  libelleMin,
  libelleMax,
}: {
  libelle: string;
  valeur: number | null;
  unite: string;
  min: number;
  max: number;
  echelle: [number, number];
  tonBas: string;
  tonHaut: string;
  libelleMin: string;
  libelleMax: string;
}) {
  const [a, b] = echelle;
  const pct = (v: number) => `${Math.min(Math.max(((v - a) / (b - a)) * 100, 0), 100)}%`;
  const classe = valeur === null ? "douce" : ton(valeur, min, max, tonBas, tonHaut);
  return (
    <div className="tuile jauge">
      <div className="jauge-tete">
        <span>{libelle}</span>
        <b className={classe}>{valeur === null ? "pas de mesure" : `${nombreFr(valeur)} ${unite}`}</b>
      </div>
      <div className={`jauge-piste ${classe}`} aria-hidden="true">
        <span className="jauge-zone" style={{ left: pct(min), width: `calc(${pct(max)} - ${pct(min)})` }} />
        {valeur !== null && <span className="jauge-valeur" style={{ left: pct(valeur) }} />}
      </div>
      <div className="jauge-pied">
        <span>
          {libelleMin} : {nombreFr(min)} {unite}
        </span>
        <span>
          {libelleMax} : {nombreFr(max)} {unite}
        </span>
      </div>
    </div>
  );
}

function Jauges({
  plante,
  piece,
  meteo,
}: {
  plante: Plante;
  piece: Piece | null;
  meteo: Inventaire["meteo"] | null;
}) {
  const r = plante.resolved;
  return (
    <div className="pieces">
      {/* Outdoors the air is neither dry nor humid: no gauge (ADR 0014). */}
      {piece?.exterieure !== true && (
        <Jauge
          libelle={piece?.estimee ? "Humidité ambiante (estimée)" : "Humidité ambiante"}
          valeur={piece?.measures.humidity ?? null}
          unite="%"
          min={r.air_sec}
          max={r.air_humide}
          echelle={[0, 100]}
          tonBas="ton-ambre"
          tonHaut="ton-teal"
          libelleMin="Min"
          libelleMax="Max"
        />
      )}
      <Jauge
        libelle={piece?.estimee ? "Température ambiante (estimée)" : "Température ambiante"}
        valeur={piece?.measures.temperature ?? null}
        unite="°C"
        min={r.froid}
        max={r.chaud}
        echelle={[r.froid - 6, r.chaud + 6]}
        tonBas="ton-bleu"
        tonHaut="ton-orange"
        libelleMin="Min"
        libelleMax="Max"
      />
      {meteo !== null && meteo.temperature !== null && (
        <div className="meteo">
          <Icone nom="cloud" taille={24} />
          <span className="texte">
            <strong>Météo extérieure</strong>
            <span>{nombreFr(meteo.temperature)} °C relevés</span>
          </span>
          {meteo.type !== null && (
            <span className={`pastille pastille--${meteo.type}`}>{meteo.type === "gel" ? "Gel" : "Canicule"}</span>
          )}
        </div>
      )}
    </div>
  );
}

function Exigences({
  plante,
  piece,
  onRefuse,
}: {
  plante: Plante;
  piece: string;
  onRefuse: () => void;
}) {
  const seuils = [
    ["air_sec", "Air sec · min", "%"],
    ["air_humide", "Air humide · max", "%"],
    ["froid", "Froid · min", "°C"],
    ["chaud", "Chaud · max", "°C"],
  ] as const;
  return (
    <div className="exigences">
      <div className="exigence">
        <span>Pièce</span>
        <b>{piece}</b>
        {plante.emplacement !== null && <small>{plante.emplacement}</small>}
      </div>
      <div className="exigence">
        <span>Rythme d&apos;arrosage</span>
        <b>
          {plante.arrosage_frequence_jours !== null ? `≈ 1× / ${plante.arrosage_frequence_jours} j` : "À documenter"}
        </b>
        <small>Selon la saison</small>
      </div>
      <div className="exigence">
        <span>Lumière</span>
        <b>{plante.lumiere ?? "À documenter"}</b>
      </div>
      <div className="exigence">
        <span>Humidité cible</span>
        <b>{plante.humidite_cible !== null ? `${nombreFr(plante.humidite_cible)} %` : "—"}</b>
        <small>Repère, n&apos;ouvre pas d&apos;État</small>
      </div>
      {seuils.map(([cle, libelle, unite]) => (
        <div className="exigence" key={cle}>
          <span>{libelle}</span>
          <b className="mono">
            {nombreFr(plante.resolved[cle])} {unite}
          </b>
          <small>{SOURCE_MOTS[plante.exigences[cle].source]}</small>
        </div>
      ))}
      {plante.pot !== null && (
        <div className="exigence">
          <span>Pot</span>
          <b>
            {plante.pot}
            {plante.pot_matiere !== null && ` · ${motMatiere(plante.pot_matiere)}`}
          </b>
        </div>
      )}
      {plante.substrat !== null && (
        <div className="exigence">
          <span>Substrat</span>
          <b>{plante.substrat}</b>
        </div>
      )}
      {plante.date_acquisition !== null && (
        <div className="exigence">
          <span>Acquise le</span>
          <b className="mono">{dateAcquisitionFr(plante.date_acquisition)}</b>
        </div>
      )}
      <div className="exigence exigence--large">
        <span>Arrosage</span>
        <b>{plante.arrosage ?? "À documenter"}</b>
      </div>
      <div className="exigence exigence--large">
        <span>Saisonnalité</span>
        <b>{plante.saisonnalite ?? "À documenter"}</b>
      </div>
      {plante.note !== null && (
        <div className="exigence exigence--large">
          <span>Note</span>
          <b>{plante.note}</b>
        </div>
      )}
      {plante.fiche !== null ? (
        <div className="exigence exigence--large">
          <span>Fiche de l&apos;espèce</span>
          {plante.fiche.note !== null && <b>{plante.fiche.note}</b>}
          {plante.fiche.hivernage != null && (
            <b>
              Hiver : {plante.fiche.hivernage}
            </b>
          )}
          <small>
            Sources :{" "}
            {plante.fiche.citations.map((c, i) => (
              <span key={c.url}>
                {i > 0 && " · "}
                <a href={c.url} target="_blank" rel="noreferrer">
                  {hoteUrl(c.url)}
                </a>
                {c.verification === "non_verifiable" && " (non vérifiable)"}
              </span>
            ))}
          </small>
          {plante.fiche.auteur === "hermes" && (
            <small>Rédigée par l&apos;agent le {dateFrancaise(plante.fiche.revise_le)}.</small>
          )}
          <RefusFiche espece={plante.fiche.espece} onRefuse={onRefuse} />
        </div>
      ) : (
        <div className="exigence exigence--large">
          <span>Fiche de l&apos;espèce</span>
          <b>Pas encore documentée</b>
          <small>L&apos;agent recherche sa fiche ; en attendant, elle suit les seuils de sa pièce.</small>
        </div>
      )}
    </div>
  );
}

// ADR 0009 (Q3b): Arnaud refuses a fiche after the fact, with a motif; the
// previous revision comes back (or the Ébauche) and the agent retries once.
function RefusFiche({ espece, onRefuse }: { espece: string; onRefuse: () => void }) {
  const [ouvert, setOuvert] = useState(false);
  const [motif, setMotif] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  if (!ouvert) {
    return (
      <button type="button" className="bouton bouton--second" onClick={() => setOuvert(true)}>
        Refuser la fiche
      </button>
    );
  }
  const envoyer = async () => {
    setEnvoi(true);
    setErreur(null);
    try {
      await apiPost("/inventory/species/refus", { espece, motif: motif.trim() });
      setOuvert(false);
      setMotif("");
      onRefuse();
    } catch {
      setErreur("Refus non enregistré, réessaie.");
    } finally {
      setEnvoi(false);
    }
  };
  return (
    <div className="refus-fiche champ">
      <label htmlFor="motif-refus">Ce qui ne va pas dans la fiche</label>
      <textarea
        id="motif-refus"
        rows={2}
        value={motif}
        onChange={(e) => setMotif(e.target.value)}
        placeholder="ex. arrosage trop fréquent pour cette espèce"
      />
      {erreur !== null && <small role="alert">{erreur}</small>}
      <div className="refus-fiche-actions">
        <button
          type="button"
          className="bouton bouton--second"
          onClick={() => setOuvert(false)}
          disabled={envoi}
        >
          Annuler
        </button>
        <button
          type="button"
          className="bouton"
          onClick={envoyer}
          disabled={envoi || motif.trim() === ""}
        >
          Refuser
        </button>
      </div>
    </div>
  );
}

export default function FichePage() {
  // useSearchParams needs a Suspense boundary under static export.
  return (
    <Suspense fallback={<FeuilleAttente chargement />}>
      <FicheInterne />
    </Suspense>
  );
}
