// Les mots du Relevé lumière (M4, #20) : clés en base, français à l'écran.

import { describe, expect, it } from "vitest";
import { motEnregistrement, motLumiere } from "./mots";

describe("motLumiere", () => {
  it("says each Relevé lumière category in French", () => {
    expect(motLumiere("sombre")).toBe("Pièce sombre");
    expect(motLumiere("naturelle")).toBe("Lumière naturelle");
    expect(motLumiere("artificielle")).toBe("Lumière artificielle");
    expect(motLumiere("indisponible")).toBe("Relevé indisponible");
  });

  it("falls back to the raw key for an unknown category", () => {
    expect(motLumiere("autre")).toBe("autre");
  });
});

describe("motEnregistrement", () => {
  it("confirms an add or an edit after the redirect", () => {
    expect(motEnregistrement("ajoutee")).toBe("Plante ajoutée à l'Inventaire");
    expect(motEnregistrement("modifiee")).toBe("Modifications enregistrées");
  });

  it("says nothing for an unknown or missing marker", () => {
    expect(motEnregistrement("autre")).toBeNull();
    expect(motEnregistrement(null)).toBeNull();
  });
});
