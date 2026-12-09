// Plan view: pure geometry and grouping, no DOM (ADR 0017).

import { describe, expect, it } from "vitest";
import {
  ZOOM_MAX,
  aPlacer,
  ajouterSommet,
  borner,
  centre,
  regrouper,
  vueSurGroupe,
  coinRose,
  deplacer,
  deplacerPoints,
  deplacerSommet,
  estPlacee,
  estZoome,
  plantesDeForme,
  positionSurPlan,
  rectangleParDefaut,
  retirerSommet,
  versPourcentage,
  vueComplete,
  zoomer,
  type FormePlan,
  type PlanDonnees,
} from "./plan";
import type { Plante } from "./types";

const salon: FormePlan = { id: "salon", type: "piece", ref: "climate.salon", label: "Salon", points: [[0, 0], [100, 0], [100, 50]], masque: false, style: null };
const massif: FormePlan = { id: "massif", type: "zone", ref: "massif", label: "Massif", points: [[0, 0], [10, 0], [10, 10]], masque: false, style: null };
const mur: FormePlan = { id: "mur", type: "decor", ref: null, label: null, points: [[0, 0], [10, 0], [10, 10]], masque: false, style: null };

const interieur: PlanDonnees = { id: "interieur", label: "Maison", largeur: 200, hauteur: 100, nord: 315, formes: [salon, mur] };
const exterieur: PlanDonnees = { id: "exterieur", label: "Jardin", largeur: 200, hauteur: 100, nord: 0, formes: [massif] };

function plante(id: string, piece: string, zone: string | null, position?: { x: number; y: number }): Plante {
  return { id, piece, zone, position } as Plante;
}

describe("centre", () => {
  it("is the centre of the bounding box", () => {
    expect(centre([[0, 0], [10, 0], [10, 20]])).toEqual({ x: 5, y: 10 });
  });
});

describe("zoom and pan", () => {
  const complete = vueComplete({ largeur: 200, hauteur: 100 });

  it("starts from the whole plan with a margin", () => {
    expect(complete).toEqual({ x: -4, y: -4, w: 208, h: 108 });
    expect(estZoome(complete, complete)).toBe(false);
  });

  it("keeps the pivot under the finger when zooming in", () => {
    const pivot = { x: 100, y: 50 };
    const vue = zoomer(complete, complete, 2, pivot);
    expect(vue.w).toBeCloseTo(104);
    expect((pivot.x - vue.x) / vue.w).toBeCloseTo((pivot.x - complete.x) / complete.w);
    expect(estZoome(vue, complete)).toBe(true);
  });

  it("never zooms out past the whole plan nor in past the maximum", () => {
    expect(zoomer(complete, complete, 0.1, { x: 0, y: 0 })).toEqual(complete);
    const loin = zoomer(complete, complete, 1000, { x: 100, y: 50 });
    expect(loin.w).toBeCloseTo(complete.w / ZOOM_MAX);
  });

  it("keeps the view inside the plan when panning", () => {
    const vue = zoomer(complete, complete, 2, { x: 100, y: 50 });
    const decale = deplacer(vue, complete, 10_000, -10_000);
    expect(decale.x + decale.w).toBeCloseTo(complete.x + complete.w);
    expect(decale.y).toBeCloseTo(complete.y);
  });

  it("centres a view as large as the plan", () => {
    expect(borner({ x: 50, y: 50, w: 300, h: 300 }, complete)).toMatchObject({ x: -4, y: -4 });
  });
});

describe("positions", () => {
  it("converts a percentage to plan units", () => {
    expect(positionSurPlan(interieur, { x: 50, y: 25 })).toEqual({ x: 100, y: 25 });
  });
});

describe("versPourcentage", () => {
  it("is the inverse of positionSurPlan", () => {
    const point = { x: 100, y: 25 };
    expect(versPourcentage(interieur, point)).toEqual({ x: 50, y: 25 });
    expect(positionSurPlan(interieur, versPourcentage(interieur, point))).toEqual(point);
  });

  it("clamps a point dropped outside the plan", () => {
    expect(versPourcentage(interieur, { x: -50, y: 900 })).toEqual({ x: 0, y: 100 });
  });
});

describe("plants and shapes", () => {
  const pothos = plante("pothos", "climate.salon", null);
  const tomate = plante("tomate", "jardin", "massif");

  it("groups plants by room for a piece and by zone for a zone", () => {
    expect(plantesDeForme(salon, [pothos, tomate])).toEqual([pothos]);
    expect(plantesDeForme(massif, [pothos, tomate])).toEqual([tomate]);
    expect(plantesDeForme(mur, [pothos, tomate])).toEqual([]);
  });

  it("waits in the tray until the plant has a position on a visible shape", () => {
    const placee = plante("pothos", "climate.salon", null, { x: 10, y: 10 });
    expect(estPlacee(pothos, interieur)).toBe(false);
    expect(estPlacee(placee, interieur)).toBe(true);
    const masque = { ...interieur, formes: [{ ...salon, masque: true }] };
    expect(estPlacee(placee, masque)).toBe(false);
  });

  it("lists, per plan, the plants still to place", () => {
    expect(aPlacer(interieur, [pothos, tomate])).toEqual([pothos]);
    expect(aPlacer(exterieur, [pothos, tomate])).toEqual([tomate]);
  });
});

describe("shape editing", () => {
  const carre: [number, number][] = [[10, 10], [60, 10], [60, 60], [10, 60]];

  it("starts a new shape as a square at the centre of the plan", () => {
    const [a, , c] = rectangleParDefaut(interieur);
    expect((a[0] + c[0]) / 2).toBeCloseTo(100, -1);
    expect((a[1] + c[1]) / 2).toBeCloseTo(50, -1);
  });

  it("moves a shape but never out of the plan", () => {
    expect(deplacerPoints(carre, 5, 5, interieur)[0]).toEqual([15, 15]);
    const colle = deplacerPoints(carre, 10_000, -10_000, interieur);
    expect(Math.max(...colle.map((p) => p[0]))).toBe(200);
    expect(Math.min(...colle.map((p) => p[1]))).toBe(0);
  });

  it("moves one vertex, kept inside the plan", () => {
    expect(deplacerSommet(carre, 2, { x: 80, y: 70 }, interieur)[2]).toEqual([80, 70]);
    expect(deplacerSommet(carre, 2, { x: 999, y: -5 }, interieur)[2]).toEqual([200, 0]);
  });

  it("adds a vertex in the middle of the longest edge", () => {
    const rect: [number, number][] = [[0, 0], [100, 0], [100, 20], [0, 20]];
    expect(ajouterSommet(rect)).toEqual([[0, 0], [50, 0], [100, 0], [100, 20], [0, 20]]);
  });

  it("keeps at least three vertices", () => {
    expect(retirerSommet(carre, 0)).toHaveLength(3);
    expect(retirerSommet(retirerSommet(carre, 0), 0)).toHaveLength(3);
  });
});

describe("coinRose", () => {
  const carre = (x: number, y: number, c: number): [number, number][] => [[x, y], [x + c, y], [x + c, y + c], [x, y + c]];
  const forme = (points: [number, number][]): FormePlan => ({ ...salon, points });
  const plan = (formes: FormePlan[]): PlanDonnees => ({ ...interieur, largeur: 1000, hauteur: 600, formes });

  it("keeps the top right when nothing is under it", () => {
    expect(coinRose(plan([forme(carre(100, 100, 300))]))).toBe("haut-droite");
  });

  it("moves the compass off a shape that sits in the top right corner", () => {
    expect(coinRose(plan([forme(carre(850, 0, 150))]))).toBe("bas-droite");
  });

  it("ignores hidden shapes", () => {
    expect(coinRose(plan([{ ...forme(carre(850, 0, 150)), masque: true }]))).toBe("haut-droite");
  });
});

describe("regrouper", () => {
  const r = (id: string, x: number, y: number) => ({ id, point: { x, y } });

  it("keeps distant pastilles apart", () => {
    const g = regrouper([r("a", 0, 0), r("b", 100, 0)], 30);
    expect(g.map((x) => x.ids)).toEqual([["a"], ["b"]]);
  });

  it("merges close ones into one group at their mean", () => {
    const g = regrouper([r("a", 0, 0), r("b", 10, 0), r("c", 500, 500)], 30);
    expect(g).toHaveLength(2);
    expect(g[0].ids).toEqual(["a", "b"]);
    expect(g[0].centre).toEqual({ x: 5, y: 0 });
  });

  it("splits again when the radius shrinks (zoom in)", () => {
    const pts = [r("a", 0, 0), r("b", 10, 0)];
    expect(regrouper(pts, 30)).toHaveLength(1);
    expect(regrouper(pts, 5)).toHaveLength(2);
  });

  it("does not depend on the input order", () => {
    const a = regrouper([r("b", 10, 0), r("a", 0, 0)], 30);
    const b = regrouper([r("a", 0, 0), r("b", 10, 0)], 30);
    expect(a).toEqual(b);
  });
});

describe("vueSurGroupe", () => {
  const complete = { x: 0, y: 0, w: 1000, h: 500 };

  it("zooms in on the group", () => {
    const v = vueSurGroupe(complete, complete, [{ x: 500, y: 250 }, { x: 520, y: 250 }]);
    expect(v.w).toBeLessThan(complete.w);
    expect(v.x + v.w / 2).toBeCloseTo(510, 0);
  });

  it("never goes past the maximum zoom", () => {
    const v = vueSurGroupe(complete, complete, [{ x: 500, y: 250 }]);
    expect(v.w).toBeGreaterThanOrEqual(complete.w / 6 - 1e-6);
  });
});
