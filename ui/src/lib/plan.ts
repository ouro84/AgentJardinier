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
