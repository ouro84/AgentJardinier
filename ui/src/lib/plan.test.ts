// Plan view: pure geometry and grouping, no DOM (ADR 0017).

import { describe, expect, it } from "vitest";
import {
  ZOOM_MAX,
  aPlacer,
  borner,
  centre,
  deplacer,
  estPlacee,
  estZoome,
  plantesDeForme,
  positionSurPlan,
  versPourcentage,
  vueComplete,
  zoomer,
  type FormePlan,
  type PlanDonnees,
} from "./plan";
import type { Plante } from "./types";

const salon: FormePlan = { id: "salon", type: "piece", ref: "climate.salon", label: "Salon", points: [[0, 0], [100, 0], [100, 50]], masque: false };
const massif: FormePlan = { id: "massif", type: "zone", ref: "massif", label: "Massif", points: [[0, 0], [10, 0], [10, 10]], masque: false };
const mur: FormePlan = { id: "mur", type: "decor", ref: null, label: null, points: [[0, 0], [10, 0], [10, 10]], masque: false };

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
