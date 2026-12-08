// Inventory search: pure matching, no DOM.

import { describe, expect, it } from "vitest";
import { normaliser, plantCorrespond } from "./recherche";

const pothos = {
  nom: "Grand pothos",
  espece: "Epipremnum aureum",
  piece: "climate.salon",
  fiche: { nom_courant: "Pothos doré" },
};
const croton = {
  nom: "Croton",
  espece: "Codiaeum variegatum",
  piece: "climate.ch_bastien",
  fiche: null,
};
const libelles: Record<string, string> = {
  "climate.salon": "Salon",
  "climate.ch_bastien": "Chambre de Bastien",
};
const libelle = (id: string) => libelles[id] ?? id;

describe("normaliser", () => {
  it("drops accents and case and trims", () => {
    expect(normaliser("  Pothos Doré ")).toBe("pothos dore");
    expect(normaliser("Éphémère")).toBe("ephemere");
  });
});

describe("plantCorrespond", () => {
  it("matches everything on an empty query", () => {
    expect(plantCorrespond(croton, "", libelle)).toBe(true);
    expect(plantCorrespond(croton, "   ", libelle)).toBe(true);
  });

  it("matches the usage name, ignoring case", () => {
    expect(plantCorrespond(pothos, "GRAND", libelle)).toBe(true);
    expect(plantCorrespond(croton, "grand", libelle)).toBe(false);
  });

  it("matches the Latin name", () => {
    expect(plantCorrespond(croton, "codiaeum", libelle)).toBe(true);
  });

  it("matches the species common name without accents", () => {
    expect(plantCorrespond(pothos, "dore", libelle)).toBe(true);
  });

  it("matches the room label, not the entity id", () => {
    expect(plantCorrespond(croton, "bastien", libelle)).toBe(true);
    expect(plantCorrespond(croton, "climate", libelle)).toBe(false);
  });

  it("requires every word of the query to match somewhere", () => {
    expect(plantCorrespond(pothos, "pothos salon", libelle)).toBe(true);
    expect(plantCorrespond(pothos, "pothos bastien", libelle)).toBe(false);
  });
});
