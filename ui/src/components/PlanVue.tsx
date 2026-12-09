// The plan itself (ADR 0017): polygon shapes in the plan's own space, drawn as
// SVG with touch-first zoom and pan (pinch, drag, wheel, buttons), the plants
// already positioned as pastilles coloured by État, and a compass rose
// pointing to the north of the plan. In the management view plants are placed
// and moved, and in the shapes mode the selected shape is moved by dragging
// its body and reshaped by dragging its vertices.

"use client";

import { useEffect, useRef, useState } from "react";
import { Icone } from "./Icone";
import { MiniFichePlan } from "./MiniFichePlan";
import { etatPlante } from "@/lib/etat";
import {
  borner,
  centre,
  coinRose,
  deplacer,
  deplacerPoints,
  deplacerSommet,
  estPlacee,
  estZoome,
  plantesDeForme,
  regrouper,
  vueSurGroupe,
  ZOOM_MAX,
  positionSurPlan,
  versPourcentage,
  vueComplete,
  zoomer,
  type Coin,
  type FormePlan,
  type PlanDonnees,
  type Point,
  type Points,
  type Vue,
} from "@/lib/plan";
import type { Plante } from "@/lib/types";

// A press that moves less than this (px) is a tap, not a drag.
const SEUIL_GLISSE = 5;

// The compass rose: a fine ring with eight ticks and a slim needle turned to
// the north of the plan; the N stays upright beside the needle's tip.
function Rose({ nord, coin }: { nord: number; coin: Coin }) {
  const a = (nord * Math.PI) / 180;
  const lettre = { x: 21.5 * Math.sin(a), y: -21.5 * Math.cos(a) };
  return (
    <svg
      className={`plan-rose plan-rose--${coin}`}
      viewBox="-32 -32 64 64"
      role="img"
      aria-label="Rose des vents : le nord est indiqué par la flèche rouge"
    >
      <circle r="30" className="plan-rose-fond" />
      <g transform={`rotate(${nord})`}>
        {Array.from({ length: 8 }, (_, k) => (
          <line
            key={k}
            x1="0"
            x2="0"
            y1="-27.5"
            y2={k % 2 === 0 ? -24.5 : -26}
            transform={`rotate(${k * 45})`}
            className="plan-rose-graduation"
          />
        ))}
        <path d="M0 -16 L4 0 L-4 0 Z" className="plan-rose-nord" />
        <path d="M0 16 L4 0 L-4 0 Z" className="plan-rose-sud" />
        <circle r="1.6" className="plan-rose-centre" />
      </g>
      <text x={lettre.x} y={lettre.y} textAnchor="middle" dominantBaseline="central" className="plan-rose-lettre">
        N
      </text>
    </svg>
  );
}

export function PlanVue({
  plan,
  plantes,
  selection,
  onChoisir,
  edition = false,
  aPoser = null,
  onPoser,
  onDeplacer,
  modeFormes = false,
  sommet = null,
  onSommet,
  onFormeChangee,
  lieu = (p) => p.piece,
}: {
  plan: PlanDonnees;
  plantes: Plante[];
  selection: string | null;
  onChoisir: (id: string | null) => void;
  // Management view (ADR 0017): a plant picked in the tray is dropped where
  // the plan is tapped; a placed pastille is dragged. Positions in percent.
  edition?: boolean;
  aPoser?: string | null;
  onPoser?: (position: Point) => void;
  onDeplacer?: (id: string, position: Point) => void;
  // Shapes mode: every shape (decor and hidden ones too) is selectable; a
  // dragged shape or vertex is committed with its new points when released.
  modeFormes?: boolean;
  sommet?: number | null;
  onSommet?: (index: number | null) => void;
  onFormeChangee?: (id: string, points: Points) => void;
  // Where a plant lives, for the mini fiche.
  lieu?: (plante: Plante) => string;
}) {
  const complete = vueComplete(plan);
  const [vue, setVue] = useState<Vue>(complete);
  const svg = useRef<SVGSVGElement>(null);
  const pointeurs = useRef(new Map<number, Point>());
  const glisse = useRef(false);
  const ecartPincement = useRef<number | null>(null);
  // The pastille being dragged and where it is now (plan units).
  // Plants whose mini fiche is open (one pastille, or a group that cannot split).
  const [ouverts, setOuverts] = useState<string[] | null>(null);
  const [largeurEcran, setLargeurEcran] = useState(600);
  const [tire, setTire] = useState<{ id: string; point: Point } | null>(null);
  const tireDepuis = useRef<Point | null>(null);
  // Shape being reshaped: its draft points, and where the drag started.
  const [brouillon, setBrouillon] = useState<{ id: string; points: Points } | null>(null);
  const geste = useRef<{
    type: "corps" | "sommet";
    index: number;
    pointPlan: Point;
    pointEcran: Point;
    points: Points;
  } | null>(null);

  useEffect(() => {
    const el = svg.current;
    if (el === null || typeof ResizeObserver === "undefined") return;
    const obs = new ResizeObserver(() => setLargeurEcran(el.getBoundingClientRect().width || 600));
    obs.observe(el);
    setLargeurEcran(el.getBoundingClientRect().width || 600);
    return () => obs.disconnect();
  }, []);

  const taille = Math.max(plan.largeur, plan.hauteur);
  const police = taille / 48;

  // Screen (client) coordinates -> plan units under the current view.
  function versPlan(clientX: number, clientY: number, courante: Vue = vue): Point {
    const boite = svg.current?.getBoundingClientRect();
    if (boite === undefined || boite.width === 0) return { x: courante.x, y: courante.y };
    return {
      x: courante.x + ((clientX - boite.left) / boite.width) * courante.w,
      y: courante.y + ((clientY - boite.top) / boite.height) * courante.h,
    };
  }

  function zoomerAuCentre(facteur: number) {
    setVue((v) => zoomer(v, complete, facteur, { x: v.x + v.w / 2, y: v.y + v.h / 2 }));
  }

  function surMolette(e: React.WheelEvent) {
    const pivot = versPlan(e.clientX, e.clientY);
    setVue((v) => zoomer(v, complete, e.deltaY < 0 ? 1.15 : 1 / 1.15, pivot));
  }

  function surAppui(e: React.PointerEvent) {
    pointeurs.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    glisse.current = false;
    if (pointeurs.current.size === 2) ecartPincement.current = null;
  }

  function surMouvement(e: React.PointerEvent) {
    const avant = pointeurs.current.get(e.pointerId);
    if (avant === undefined) return;
    const maintenant = { x: e.clientX, y: e.clientY };
    pointeurs.current.set(e.pointerId, maintenant);
    const boite = svg.current?.getBoundingClientRect();
    if (boite === undefined || boite.width === 0) return;

    if (pointeurs.current.size === 2) {
      const [a, b] = [...pointeurs.current.values()];
      const ecart = Math.hypot(a.x - b.x, a.y - b.y);
      const milieu = versPlan((a.x + b.x) / 2, (a.y + b.y) / 2);
      if (ecartPincement.current !== null && ecartPincement.current > 0) {
        const facteur = ecart / ecartPincement.current;
        setVue((v) => zoomer(v, complete, facteur, milieu));
      }
      ecartPincement.current = ecart;
      glisse.current = true;
      return;
    }

    const dx = maintenant.x - avant.x;
    const dy = maintenant.y - avant.y;
    if (!glisse.current && Math.hypot(dx, dy) < SEUIL_GLISSE) return;
    if (!glisse.current) svg.current?.setPointerCapture(e.pointerId);
    glisse.current = true;
    if (!estZoome(vue, complete)) return;
    setVue((v) => deplacer(v, complete, (-dx / boite.width) * v.w, (-dy / boite.height) * v.h));
  }

  function surRelache(e: React.PointerEvent) {
    pointeurs.current.delete(e.pointerId);
    ecartPincement.current = null;
    // A drag must not also select the shape under the finger.
    window.setTimeout(() => {
      glisse.current = false;
    }, 0);
  }

  function surClic(e: React.MouseEvent) {
    if (glisse.current) return;
    if (aPoser === null) setOuverts(null); // a tap on the plan closes the mini fiche
    if (!edition || aPoser === null || onPoser === undefined) return;
    onPoser(versPourcentage(plan, versPlan(e.clientX, e.clientY)));
  }

  function appuiPastille(e: React.PointerEvent, plante: Plante, spot: Point) {
    if (!edition) return;
    e.stopPropagation(); // not a pan of the plan
    e.currentTarget.setPointerCapture(e.pointerId);
    tireDepuis.current = { x: e.clientX, y: e.clientY };
    setTire({ id: plante.id, point: spot });
  }

  function mouvementPastille(e: React.PointerEvent) {
    if (tire === null) return;
    setTire({ id: tire.id, point: versPlan(e.clientX, e.clientY) });
  }

  function relachePastille(e: React.PointerEvent) {
    if (tire === null) return;
    const depart = tireDepuis.current;
    const bouge = depart !== null && Math.hypot(e.clientX - depart.x, e.clientY - depart.y) >= SEUIL_GLISSE;
    if (bouge && onDeplacer !== undefined) onDeplacer(tire.id, versPourcentage(plan, tire.point));
    if (!bouge) setOuverts([tire.id]);
    tireDepuis.current = null;
    setTire(null);
  }

  function debutGeste(
    e: React.PointerEvent,
    forme: FormePlan,
    type: "corps" | "sommet",
    index: number,
  ) {
    e.stopPropagation(); // not a pan of the plan
    e.currentTarget.setPointerCapture(e.pointerId);
    geste.current = {
      type,
      index,
      pointPlan: versPlan(e.clientX, e.clientY),
      pointEcran: { x: e.clientX, y: e.clientY },
      points: forme.points,
    };
    setBrouillon({ id: forme.id, points: forme.points });
    if (type === "sommet") onSommet?.(index);
  }

  function mouvementGeste(e: React.PointerEvent) {
    const g = geste.current;
    if (g === null || brouillon === null) return;
    const ici = versPlan(e.clientX, e.clientY);
    setBrouillon({
      id: brouillon.id,
      points:
        g.type === "corps"
          ? deplacerPoints(g.points, ici.x - g.pointPlan.x, ici.y - g.pointPlan.y, plan)
          : deplacerSommet(g.points, g.index, ici, plan),
    });
  }

  function finGeste(e: React.PointerEvent) {
    const g = geste.current;
    geste.current = null;
    if (g === null || brouillon === null) return;
    const bouge = Math.hypot(e.clientX - g.pointEcran.x, e.clientY - g.pointEcran.y) >= SEUIL_GLISSE;
    if (bouge) {
      glisse.current = true; // the release must not also be a tap on a shape
      onFormeChangee?.(brouillon.id, brouillon.points);
    }
    setBrouillon(null);
  }

  function choisir(forme: FormePlan) {
    if (glisse.current) return;
    if (modeFormes) {
      onChoisir(forme.id);
      return;
    }
    if (forme.type === "decor") return;
    if (edition && aPoser !== null) return; // the tap places the plant
    onChoisir(selection === forme.id ? null : forme.id);
  }

  const visibles = modeFormes ? plan.formes : plan.formes.filter((f) => !f.masque);
  const placees = plantes.filter((p) => estPlacee(p, plan));

  // Pastilles keep the same size on screen whatever the zoom; close ones merge
  // into a numbered group that splits as the plan is zoomed in.
  const unite = vue.w / Math.max(largeurEcran, 1);
  const rPastille = (edition ? 13 : 11) * unite;
  const rGroupe = 16 * unite;
  const reperes = placees.map((p) => ({
    id: p.id,
    point: tire !== null && tire.id === p.id ? tire.point : positionSurPlan(plan, p.position as Point),
  }));
  const groupes = [
    ...regrouper(
      reperes.filter((r) => tire === null || r.id !== tire.id),
      rPastille * 2.4,
    ),
    ...reperes.filter((r) => tire !== null && r.id === tire.id).map((r) => ({ ids: [r.id], centre: r.point })),
  ];

  function ouvrirGroupe(ids: string[], centreGroupe: Point, peutSeparer: boolean) {
    if (!peutSeparer) {
      setOuverts(ids);
      return;
    }
    const membres = reperes.filter((r) => ids.includes(r.id)).map((r) => r.point);
    setVue((v) => vueSurGroupe(v, complete, membres.length > 0 ? membres : [centreGroupe]));
  }

  return (
    <div className="plan-cadre">
      <div className="plan-scene">
      <svg
        ref={svg}
        style={{ aspectRatio: `${complete.w} / ${complete.h}` }}
        className={`plan-svg${edition && aPoser !== null ? " plan-svg--pose" : ""}`}
        viewBox={`${vue.x} ${vue.y} ${vue.w} ${vue.h}`}
        role="group"
        aria-label={`Plan : ${plan.label}`}
        onWheel={surMolette}
        onClick={surClic}
        onPointerDown={surAppui}
        onPointerMove={surMouvement}
        onPointerUp={surRelache}
        onPointerCancel={surRelache}
      >
        <defs>
          <pattern id="plan-grille" width={taille / 40} height={taille / 40} patternUnits="userSpaceOnUse">
            <circle cx={taille / 80} cy={taille / 80} r={taille / 1100} className="plan-grille-point" />
          </pattern>
        </defs>
        <rect
          x={complete.x}
          y={complete.y}
          width={complete.w}
          height={complete.h}
          fill="url(#plan-grille)"
          pointerEvents="none"
        />
        {visibles.map((forme) => {
          const interactive = forme.type !== "decor" || modeFormes;
          const dedans = plantesDeForme(forme, plantes).length;
          const points = brouillon !== null && brouillon.id === forme.id ? brouillon.points : forme.points;
          const milieu = centre(points);
          const actif = selection === forme.id;
          const libelle = forme.label ?? "";
          // A name never runs past its shape: the type shrinks to the width.
          const largeurForme = Math.max(...points.map((p) => p[0])) - Math.min(...points.map((p) => p[0]));
          const taillePolice = Math.min(
            forme.type !== "decor" ? police : police * 0.8,
            17 * unite, // never bigger than 17 px on screen: a zoomed-in plan stays readable
            Math.max(police * 0.5, largeurForme / (Math.max(libelle.length, 4) * 0.62)),
          );
          return (
            <g key={forme.id}>
              <polygon
                points={points.map((p) => p.join(",")).join(" ")}
                className={`plan-forme plan-forme--${forme.type}${forme.style !== null ? ` plan-forme--${forme.style}` : ""}${actif ? " plan-forme--active" : ""}${forme.masque ? " plan-forme--masque" : ""}`}
                vectorEffect="non-scaling-stroke"
                role={interactive ? "button" : undefined}
                tabIndex={interactive ? 0 : undefined}
                aria-pressed={interactive ? actif : undefined}
                aria-label={
                  interactive
                    ? `${libelle}, ${dedans} plante${dedans > 1 ? "s" : ""}`
                    : undefined
                }
                onClick={() => choisir(forme)}
                onPointerDown={modeFormes && actif ? (e) => debutGeste(e, forme, "corps", -1) : undefined}
                onPointerMove={modeFormes && actif ? mouvementGeste : undefined}
                onPointerUp={modeFormes && actif ? finGeste : undefined}
                onPointerCancel={modeFormes && actif ? finGeste : undefined}
                onKeyDown={(e) => {
                  if (interactive && (e.key === "Enter" || e.key === " ")) {
                    e.preventDefault();
                    onChoisir(actif ? null : forme.id);
                  }
                }}
              />
              {libelle !== "" && (
                <text
                  x={milieu.x}
                  y={milieu.y}
                  textAnchor="middle"
                  dominantBaseline="middle"
                  className={`plan-libelle${forme.type !== "decor" ? "" : " plan-libelle--decor"}`}
                  fontSize={taillePolice}
                  pointerEvents="none"
                >
                  {libelle}
                  {forme.type !== "decor" && dedans > 0 && (
                    <tspan x={milieu.x} dy={taillePolice * 1.3} className="plan-compte" fontSize={taillePolice * 0.8}>
                      {dedans} plante{dedans > 1 ? "s" : ""}
                    </tspan>
                  )}
                </text>
              )}
            </g>
          );
        })}

        {modeFormes &&
          visibles
            .filter((f) => f.id === selection)
            .flatMap((forme) => {
              const points = brouillon !== null && brouillon.id === forme.id ? brouillon.points : forme.points;
              return points.map((p, i) => (
                <circle
                  key={`${forme.id}-${i}`}
                  cx={p[0]}
                  cy={p[1]}
                  r={taille / 70}
                  className={`plan-sommet${sommet === i ? " plan-sommet--choisi" : ""}`}
                  vectorEffect="non-scaling-stroke"
                  onPointerDown={(e) => debutGeste(e, forme, "sommet", i)}
                  onPointerMove={mouvementGeste}
                  onPointerUp={finGeste}
                  onPointerCancel={finGeste}
                  onClick={(e) => e.stopPropagation()}
                />
              ));
            })}

        {groupes.map((g) => {
          if (g.ids.length > 1) {
            const peutSeparer = vue.w > complete.w / ZOOM_MAX + 1e-6;
            return (
              <g
                key={g.ids.join("+")}
                className="plan-groupe"
                role="button"
                tabIndex={0}
                aria-label={`${g.ids.length} plantes, ${peutSeparer ? "zoomer pour les séparer" : "voir la liste"}`}
                pointerEvents={modeFormes ? "none" : undefined}
                onPointerDown={(e) => e.stopPropagation()}
                onClick={(e) => {
                  e.stopPropagation();
                  ouvrirGroupe(g.ids, g.centre, peutSeparer);
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    ouvrirGroupe(g.ids, g.centre, peutSeparer);
                  }
                }}
              >
                <circle cx={g.centre.x} cy={g.centre.y} r={rGroupe} className="plan-groupe-rond" vectorEffect="non-scaling-stroke" />
                <text
                  x={g.centre.x}
                  y={g.centre.y}
                  textAnchor="middle"
                  dominantBaseline="central"
                  fontSize={rGroupe * 1.05}
                  className="plan-groupe-nombre"
                  pointerEvents="none"
                >
                  {g.ids.length}
                </text>
              </g>
            );
          }
          const plante = placees.find((p) => p.id === g.ids[0]);
          if (plante === undefined) return null;
          const spot = g.centre;
          const etat = etatPlante(plante);
          const choisie = ouverts !== null && ouverts.includes(plante.id);
          const rond = (
            <>
              {choisie && <circle cx={spot.x} cy={spot.y} r={rPastille * 1.7} className="plan-pastille-halo" vectorEffect="non-scaling-stroke" />}
              <circle
                cx={spot.x}
                cy={spot.y}
                r={rPastille}
                className={`plan-pastille${edition ? " plan-pastille--mobile" : ""}`}
                style={{ fill: etat.feuille }}
              />
              {choisie && (
                <text
                  x={spot.x + rPastille * 2.1}
                  y={spot.y}
                  dominantBaseline="central"
                  fontSize={13 * unite}
                  className="plan-libelle plan-libelle--plante"
                  style={{ strokeWidth: 4 * unite }}
                  pointerEvents="none"
                >
                  {plante.nom}
                </text>
              )}
            </>
          );
          if (modeFormes) {
            return (
              <g key={plante.id} pointerEvents="none" aria-hidden="true">
                {rond}
              </g>
            );
          }
          if (edition) {
            return (
              <g
                key={plante.id}
                role="img"
                aria-label={`${plante.nom} · ${etat.libelle} (glisser pour déplacer)`}
                onPointerDown={(e) => appuiPastille(e, plante, spot)}
                onPointerMove={mouvementPastille}
                onPointerUp={relachePastille}
                onPointerCancel={relachePastille}
                onClick={(e) => e.stopPropagation()}
              >
                {rond}
              </g>
            );
          }
          return (
            <g
              key={plante.id}
              className="plan-point"
              role="button"
              tabIndex={0}
              aria-pressed={choisie}
              aria-label={`${plante.nom} · ${etat.libelle}`}
              onPointerDown={(e) => e.stopPropagation()}
              onClick={(e) => {
                e.stopPropagation();
                setOuverts(choisie ? null : [plante.id]);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setOuverts(choisie ? null : [plante.id]);
                }
              }}
            >
              {rond}
            </g>
          );
        })}
      </svg>

      <Rose nord={plan.nord} coin={coinRose(plan)} />

      <div className="plan-outils" role="group" aria-label="Zoom du plan">
        <button type="button" onClick={() => zoomerAuCentre(1.5)} aria-label="Zoom avant">
          <Icone nom="add" taille={20} />
        </button>
        <button type="button" onClick={() => zoomerAuCentre(1 / 1.5)} aria-label="Zoom arrière">
          <span aria-hidden="true" className="plan-moins" />
        </button>
        <button
          type="button"
          onClick={() => setVue(borner(complete, complete))}
          disabled={!estZoome(vue, complete)}
          aria-label="Revoir tout le plan"
        >
          <Icone nom="grid_view" taille={20} />
        </button>
      </div>
      </div>
      {ouverts !== null && (
        <MiniFichePlan
          plantes={plantes.filter((p) => ouverts.includes(p.id))}
          plan={plan.id}
          lieu={lieu}
          onFermer={() => setOuverts(null)}
        />
      )}
    </div>
  );
}
