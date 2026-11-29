// Add-form draft (impeccable adapt, 2026-11-29): survives a tab reload or
// an app switch on the phone; storage may be missing or throw.

import { describe, expect, it } from "vitest";
import { effacerBrouillon, ecrireBrouillon, lireBrouillon, type StockageMin } from "./brouillon";

function memoire(): StockageMin & { donnees: Map<string, string> } {
  const donnees = new Map<string, string>();
  return {
    donnees,
    getItem: (cle) => donnees.get(cle) ?? null,
    setItem: (cle, valeur) => void donnees.set(cle, valeur),
    removeItem: (cle) => void donnees.delete(cle),
  };
}

const casse: StockageMin = {
  getItem: () => {
    throw new Error("blocked");
  },
  setItem: () => {
    throw new Error("blocked");
  },
  removeItem: () => {
    throw new Error("blocked");
  },
};

describe("brouillon", () => {
  it("round-trips a draft", () => {
    const stockage = memoire();
    ecrireBrouillon(stockage, { nom: "Ficus", espece: "" });
    expect(lireBrouillon(stockage)).toEqual({ nom: "Ficus", espece: "" });
  });

  it("does not keep an empty draft", () => {
    const stockage = memoire();
    ecrireBrouillon(stockage, { nom: "Ficus" });
    ecrireBrouillon(stockage, { nom: "  ", espece: "" });
    expect(lireBrouillon(stockage)).toBeNull();
  });

  it("clears the draft", () => {
    const stockage = memoire();
    ecrireBrouillon(stockage, { nom: "Ficus" });
    effacerBrouillon(stockage);
    expect(lireBrouillon(stockage)).toBeNull();
  });

  it("ignores a corrupted draft", () => {
    const stockage = memoire();
    stockage.setItem("agentjardinier.brouillon.nouvelle", "{pas du json");
    expect(lireBrouillon(stockage)).toBeNull();
  });

  it("never throws when storage is missing or blocked", () => {
    expect(lireBrouillon(null)).toBeNull();
    expect(lireBrouillon(casse)).toBeNull();
    expect(() => ecrireBrouillon(casse, { nom: "Ficus" })).not.toThrow();
    expect(() => effacerBrouillon(casse)).not.toThrow();
  });
});
