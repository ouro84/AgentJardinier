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
  // Decor only: how it is drawn (garden ground, building, water, paving).
  style: "jardin" | "bati" | "eau" | "dalle" | null;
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

// -- Compass rose corner ----------------------------------------------------------

export type Coin = "haut-droite" | "bas-droite" | "haut-gauche" | "bas-gauche";

export function dansPolygone(point: Point, points: Points): boolean {
  let dedans = false;
  points.forEach(([x1, y1], i) => {
    const [x2, y2] = points[(i + 1) % points.length];
    if (y1 > point.y !== y2 > point.y && point.x < ((x2 - x1) * (point.y - y1)) / (y2 - y1) + x1) dedans = !dedans;
  });
  return dedans;
}

// The corner of the plan with the least drawing under it, so that the compass
// never hides a room. Ties keep the order top right, bottom right, top left,
// bottom left.
export function coinRose(plan: PlanDonnees): Coin {
  const cote = Math.max(plan.largeur, plan.hauteur) * 0.14;
  const coins: { coin: Coin; x0: number; y0: number }[] = [
    { coin: "haut-droite", x0: plan.largeur - cote, y0: 0 },
    { coin: "bas-droite", x0: plan.largeur - cote, y0: plan.hauteur - cote },
    { coin: "haut-gauche", x0: 0, y0: 0 },
    { coin: "bas-gauche", x0: 0, y0: plan.hauteur - cote },
  ];
  const formes = plan.formes.filter((f) => !f.masque);
  let meilleur = coins[0].coin;
  let moins = Infinity;
  for (const { coin, x0, y0 } of coins) {
    let sous = 0;
    for (let i = 0; i < 6; i++) {
      for (let j = 0; j < 6; j++) {
        const p = { x: x0 + ((i + 0.5) / 6) * cote, y: y0 + ((j + 0.5) / 6) * cote };
        if (formes.some((f) => dansPolygone(p, f.points))) sous++;
      }
    }
    if (sous < moins) {
      moins = sous;
      meilleur = coin;
    }
  }
  return meilleur;
}

// -- Clusters of pastilles (Google Maps style) --------------------------------

export interface Repere {
  id: string;
  point: Point;
}

export interface Groupe {
  ids: string[];
  centre: Point;
}

// Pastilles closer than `rayon` (plan units, so the caller converts a screen
// distance with the current zoom) merge into one group, placed at the mean of
// its members. Zooming in shrinks `rayon`, so the group splits; zooming out
// merges again. Deterministic: members are visited in id order.
export function regrouper(reperes: Repere[], rayon: number): Groupe[] {
  const groupes: { ids: string[]; somme: Point }[] = [];
  for (const r of [...reperes].sort((a, b) => a.id.localeCompare(b.id))) {
    const cible = groupes.find(
      (g) => Math.hypot(g.somme.x / g.ids.length - r.point.x, g.somme.y / g.ids.length - r.point.y) <= rayon,
    );
    if (cible === undefined) {
      groupes.push({ ids: [r.id], somme: { ...r.point } });
    } else {
      cible.ids.push(r.id);
      cible.somme = { x: cible.somme.x + r.point.x, y: cible.somme.y + r.point.y };
    }
  }
  return groupes.map((g) => ({ ids: g.ids, centre: { x: g.somme.x / g.ids.length, y: g.somme.y / g.ids.length } }));
}

// The view that opens a group: centred on it, at least twice closer than now
// and wide enough to hold its members with some air around.
export function vueSurGroupe(vue: Vue, complete: Vue, membres: Point[]): Vue {
  const xs = membres.map((p) => p.x);
  const ys = membres.map((p) => p.y);
  const largeurMembres = Math.max(...xs) - Math.min(...xs);
  const cible = Math.max(complete.w / ZOOM_MAX, Math.min(vue.w / 2.2, largeurMembres * 2.5 || vue.w));
  const echelle = cible / vue.w;
  const hauteur = vue.h * echelle;
  const milieu = { x: (Math.min(...xs) + Math.max(...xs)) / 2, y: (Math.min(...ys) + Math.max(...ys)) / 2 };
  return borner({ x: milieu.x - cible / 2, y: milieu.y - hauteur / 2, w: cible, h: hauteur }, complete);
}

// Link to a plant's fiche from the plan: `de=plan` brings the back button and
// the menu highlight back to the plan the person came from.
export function lienFiche(plante: Pick<Plante, "id">, plan: PlanDonnees["id"]): string {
  return `/plante?id=${encodeURIComponent(plante.id)}&de=plan&plan=${plan}`;
}
