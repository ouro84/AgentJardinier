// The plan itself (ADR 0017): polygon shapes in the plan's own space, drawn as
// SVG with touch-first zoom and pan (pinch, drag, wheel, buttons), the plants
// already positioned as pastilles coloured by État, and a compass rose
// pointing to the north of the plan. In the management view plants are placed
// and moved, and in the shapes mode the selected shape is moved by dragging
// its body and reshaped by dragging its vertices.

"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { Icone } from "./Icone";
import { etatPlante } from "@/lib/etat";
import {
  borner,
  centre,
  deplacer,
  deplacerPoints,
  deplacerSommet,
  estPlacee,
  estZoome,
  plantesDeForme,
  positionSurPlan,
  versPourcentage,
  vueComplete,
  zoomer,
  type FormePlan,
  type PlanDonnees,
  type Point,
  type Points,
  type Vue,
} from "@/lib/plan";
import type { Plante } from "@/lib/types";

// A press that moves less than this (px) is a tap, not a drag.
const SEUIL_GLISSE = 5;

function Rose({ nord }: { nord: number }) {
  return (
    <svg className="plan-rose" viewBox="-30 -30 60 60" role="img" aria-label="Rose des vents : le nord est indiqué par la flèche">
      <circle r="27" className="plan-rose-fond" />
      <g transform={`rotate(${nord})`}>
        <path d="M0 -22 L7 4 L0 0 L-7 4 Z" className="plan-rose-nord" />
        <path d="M0 22 L7 -4 L0 0 L-7 -4 Z" className="plan-rose-sud" />
        <text y="-24" textAnchor="middle" className="plan-rose-lettre">
          N
        </text>
      </g>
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
}) {
  const complete = vueComplete(plan);
  const [vue, setVue] = useState<Vue>(complete);
  const svg = useRef<SVGSVGElement>(null);
  const pointeurs = useRef(new Map<number, Point>());
  const glisse = useRef(false);
  const ecartPincement = useRef<number | null>(null);
  // The pastille being dragged and where it is now (plan units).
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
    if (!edition || aPoser === null || glisse.current || onPoser === undefined) return;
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

  return (
    <div className="plan-cadre">
      <svg
        ref={svg}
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
        {visibles.map((forme) => {
          const interactive = forme.type !== "decor" || modeFormes;
          const dedans = plantesDeForme(forme, plantes).length;
          const points = brouillon !== null && brouillon.id === forme.id ? brouillon.points : forme.points;
          const milieu = centre(points);
          const actif = selection === forme.id;
          const libelle = forme.label ?? "";
          return (
            <g key={forme.id}>
              <polygon
                points={points.map((p) => p.join(",")).join(" ")}
                className={`plan-forme plan-forme--${forme.type}${actif ? " plan-forme--active" : ""}${forme.masque ? " plan-forme--masque" : ""}`}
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
                  fontSize={forme.type !== "decor" ? police : police * 0.8}
                  pointerEvents="none"
                >
                  {libelle}
                  {forme.type !== "decor" && dedans > 0 && (
                    <tspan x={milieu.x} dy={police * 1.25} className="plan-compte" fontSize={police * 0.85}>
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

        {placees.map((plante) => {
          const enCours = tire !== null && tire.id === plante.id ? tire.point : null;
          const spot = enCours ?? positionSurPlan(plan, plante.position as Point);
          const etat = etatPlante(plante);
          const rond = (
            <circle
              cx={spot.x}
              cy={spot.y}
              r={taille / (edition ? 60 : 80)}
              className={`plan-pastille${edition ? " plan-pastille--mobile" : ""}`}
              style={{ fill: etat.feuille }}
            />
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
            <Link key={plante.id} href={`/plante?id=${encodeURIComponent(plante.id)}`} aria-label={`${plante.nom} · ${etat.libelle}`}>
              {rond}
            </Link>
          );
        })}
      </svg>

      <Rose nord={plan.nord} />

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
  );
}
