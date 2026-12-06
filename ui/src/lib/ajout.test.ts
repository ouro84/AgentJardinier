// Add-by-photo flow (issue #21 PR C, shape brief 2026-11-29): the pure parts.

import { describe, expect, it } from "vitest";
import { DETAILS_VIDES, detailsEnvoyes, dimensionsReduites, motConfiance, nomSuggere, pieceParDefaut } from "./ajout";

describe("dimensionsReduites", () => {
  it("scales the long side down to 1024 px, keeping the ratio", () => {
    expect(dimensionsReduites(4032, 3024)).toEqual({ largeur: 1024, hauteur: 768 });
    expect(dimensionsReduites(3000, 4000)).toEqual({ largeur: 768, hauteur: 1024 });
  });

  it("never upscales a small photo", () => {
    expect(dimensionsReduites(800, 600)).toEqual({ largeur: 800, hauteur: 600 });
  });
});

describe("nomSuggere", () => {
  it("offers the common name when it is free", () => {
    expect(nomSuggere("pothos", [], "Salon")).toBe("Pothos");
  });

  it("adds the room when the name is taken, whatever the case", () => {
    expect(nomSuggere("Pothos", ["pothos"], "Bureau")).toBe("Pothos (Bureau)");
  });

  it("numbers it when the room-qualified name is taken too", () => {
    expect(nomSuggere("Pothos", ["Pothos", "Pothos (Bureau)"], "Bureau")).toBe("Pothos 2");
    expect(nomSuggere("Pothos", ["Pothos", "Pothos (Bureau)", "Pothos 2"], "Bureau")).toBe("Pothos 3");
  });
});

describe("motConfiance", () => {
  it("says the confidence in words, never as a percentage", () => {
    expect(motConfiance(0.95)).toBe("très probable");
    expect(motConfiance(0.6)).toBe("probable");
    expect(motConfiance(0.2)).toBe("possible");
    expect(motConfiance(null)).toBeNull();
  });
});

describe("pieceParDefaut", () => {
  const pieces = [{ entity_id: "climate.salon" }, { entity_id: "climate.bureau" }];

  it("preselects the room of the last plant added", () => {
    expect(pieceParDefaut(pieces, [{ piece: "climate.salon" }, { piece: "climate.bureau" }])).toBe("climate.bureau");
  });

  it("falls back to the first room", () => {
    expect(pieceParDefaut(pieces, [])).toBe("climate.salon");
    expect(pieceParDefaut(pieces, [{ piece: "climate.disparue" }])).toBe("climate.salon");
  });
});

describe("detailsEnvoyes", () => {
  it("sends nothing when the block was left empty", () => {
    expect(detailsEnvoyes(DETAILS_VIDES)).toEqual({});
    expect(detailsEnvoyes({ ...DETAILS_VIDES, pot: "   ", note: " " })).toEqual({});
  });

  it("sends only the filled fields, trimmed", () => {
    expect(
      detailsEnvoyes({
        ...DETAILS_VIDES,
        emplacement: " près de la fenêtre ",
        potMatiere: "terracotta",
        dateAcquisition: "2026-11-02",
      }),
    ).toEqual({ emplacement: "près de la fenêtre", pot_matiere: "terracotta", date_acquisition: "2026-11-02" });
  });
});
