// Plan view (ADR 0017): pure geometry and plant grouping, no DOM. The plan is
// a human view - nothing here feeds the Boucle.

import type { Plante } from "./types";

export interface Point {
  x: number;
  y: number;
}

export interface FormePlan {
  id: string;
  type: "piece" | "zone" | "decor";
  ref: string | null;
  label: string | null;
  points: [number, number][];
  masque: boolean;
}

export interface PlanDonnees {
  id: "interieur" | "exterieur";
  label: string;
  largeur: number;
  hauteur: number;
  // Direction of the north on the plan, degrees clockwise from the top.
  nord: number;
  formes: FormePlan[];
}

export interface PlansReponse {
  plans: PlanDonnees[];
}

export interface Vue {
  x: number;
  y: number;
  w: number;
  h: number;
}

export const ZOOM_MAX = 6;

// Centre of a polygon's bounding box: robust for the L-shaped rooms, and the
// label never leaves a convex hull by much.
export function centre(points: [number, number][]): Point {
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  return { x: (Math.min(...xs) + Math.max(...xs)) / 2, y: (Math.min(...ys) + Math.max(...ys)) / 2 };
}

// The whole plan with a margin, the view every zoom starts from.
export function vueComplete(plan: Pick<PlanDonnees, "largeur" | "hauteur">): Vue {
  const marge = Math.max(plan.largeur, plan.hauteur) * 0.02;
  return { x: -marge, y: -marge, w: plan.largeur + 2 * marge, h: plan.hauteur + 2 * marge };
}

// Zoom by `facteur` (> 1 zooms in) around `pivot`, which stays under the
// finger/cursor. Clamped between the whole plan and ZOOM_MAX times closer.
export function zoomer(vue: Vue, complete: Vue, facteur: number, pivot: Point): Vue {
  const largeur = Math.min(complete.w, Math.max(complete.w / ZOOM_MAX, vue.w / facteur));
  const echelle = largeur / vue.w;
  const hauteur = vue.h * echelle;
  return borner(
    {
      x: pivot.x - (pivot.x - vue.x) * echelle,
      y: pivot.y - (pivot.y - vue.y) * echelle,
      w: largeur,
      h: hauteur,
    },
    complete,
  );
}

// Keep the view inside the whole plan (a view as large as the plan is centred).
export function borner(vue: Vue, complete: Vue): Vue {
  const x = vue.w >= complete.w ? complete.x : Math.min(Math.max(vue.x, complete.x), complete.x + complete.w - vue.w);
  const y = vue.h >= complete.h ? complete.y : Math.min(Math.max(vue.y, complete.y), complete.y + complete.h - vue.h);
  return { ...vue, x, y };
}

export function deplacer(vue: Vue, complete: Vue, dx: number, dy: number): Vue {
  return borner({ ...vue, x: vue.x + dx, y: vue.y + dy }, complete);
}

export function estZoome(vue: Vue, complete: Vue): boolean {
  return vue.w < complete.w - 1e-6;
}

// A plant's position is a percentage (0-100) of the plan's width and height,
// so it does not depend on the display size.
export function positionSurPlan(plan: Pick<PlanDonnees, "largeur" | "hauteur">, position: Point): Point {
  return { x: (position.x / 100) * plan.largeur, y: (position.y / 100) * plan.hauteur };
}

// The inverse: a point in plan units to a position in percent, clamped to the plan.
export function versPourcentage(plan: Pick<PlanDonnees, "largeur" | "hauteur">, point: Point): Point {
  const borne = (v: number) => Math.min(100, Math.max(0, v));
  return { x: borne((point.x / plan.largeur) * 100), y: borne((point.y / plan.hauteur) * 100) };
}

export function plantesDeForme(forme: FormePlan, plantes: Plante[]): Plante[] {
  if (forme.ref === null) return [];
  if (forme.type === "zone") return plantes.filter((p) => p.zone === forme.ref);
  if (forme.type === "piece") return plantes.filter((p) => p.zone === null && p.piece === forme.ref);
  return [];
}

// The plan a plant lives on: a Zone means outdoors (ADR 0014).
export function planDePlante(plante: Plante): PlanDonnees["id"] {
  return plante.zone !== null ? "exterieur" : "interieur";
}

// A plant is shown on the plan only when it has a position and the shape of
// its room or zone is visible; otherwise it waits in the « à placer » tray.
export function estPlacee(plante: Plante, plan: PlanDonnees): boolean {
  if (plante.position == null) return false;
  return plan.formes.some((f) => !f.masque && plantesDeForme(f, [plante]).length === 1);
}

export function aPlacer(plan: PlanDonnees, plantes: Plante[]): Plante[] {
  return plantes.filter((p) => planDePlante(p) === plan.id && !estPlacee(p, plan));
}

// -- Shape editing (ADR 0017): pure helpers on a polygon's points ---------------

export type Points = [number, number][];

const dansPlan = (plan: Pick<PlanDonnees, "largeur" | "hauteur">, [x, y]: [number, number]): [number, number] => [
  Math.min(plan.largeur, Math.max(0, x)),
  Math.min(plan.hauteur, Math.max(0, y)),
];

// A new shape starts as a square (15% of the plan's larger side) at the centre.
export function rectangleParDefaut(plan: Pick<PlanDonnees, "largeur" | "hauteur">): Points {
  const cote = Math.max(plan.largeur, plan.hauteur) * 0.15;
  const x = (plan.largeur - cote) / 2;
  const y = (plan.hauteur - cote) / 2;
  return [
    [x, y],
    [x + cote, y],
    [x + cote, y + cote],
    [x, y + cote],
  ].map(([a, b]) => [Math.round(a), Math.round(b)]) as Points;
}

// Move a whole shape; the move is cut short so that no point leaves the plan.
export function deplacerPoints(
  points: Points,
  dx: number,
  dy: number,
  plan: Pick<PlanDonnees, "largeur" | "hauteur">,
): Points {
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const mx = Math.min(plan.largeur - Math.max(...xs), Math.max(-Math.min(...xs), dx));
  const my = Math.min(plan.hauteur - Math.max(...ys), Math.max(-Math.min(...ys), dy));
  return points.map(([x, y]) => [Math.round(x + mx), Math.round(y + my)]);
}

export function deplacerSommet(
  points: Points,
  index: number,
  point: Point,
  plan: Pick<PlanDonnees, "largeur" | "hauteur">,
): Points {
  const [x, y] = dansPlan(plan, [Math.round(point.x), Math.round(point.y)]);
  return points.map((p, i) => (i === index ? [x, y] : p));
}

// A vertex in the middle of the longest edge: the way to give a shape a notch or a bay.
export function ajouterSommet(points: Points): Points {
  let meilleur = 0;
  let longueur = -1;
  points.forEach((p, i) => {
    const q = points[(i + 1) % points.length];
    const d = Math.hypot(q[0] - p[0], q[1] - p[1]);
    if (d > longueur) {
      longueur = d;
      meilleur = i;
    }
  });
  const a = points[meilleur];
  const b = points[(meilleur + 1) % points.length];
  const milieu: [number, number] = [Math.round((a[0] + b[0]) / 2), Math.round((a[1] + b[1]) / 2)];
  return [...points.slice(0, meilleur + 1), milieu, ...points.slice(meilleur + 1)];
}

// A shape keeps at least three vertices.
export function retirerSommet(points: Points, index: number): Points {
  return points.length <= 3 ? points : points.filter((_, i) => i !== index);
}
