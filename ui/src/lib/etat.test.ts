import { describe, expect, it } from "vitest";
import { etatPlante } from "./etat";
import { motDeclaration } from "./mots";
import type { Plante } from "./types";

function plante(ids: string[], labels: string[]): Plante {
  return { etats: { ids, labels } } as unknown as Plante;
}

describe("etatPlante", () => {
  it("is in the zone without any État", () => {
    expect(etatPlante(plante([], [])).teinte).toBe("ok");
  });

  it("keeps the room États ahead of the forecast ones", () => {
    const etat = etatPlante(plante(["chaud", "gel_prevu"], ["chaud", "gel prévu"]));
    expect(etat.teinte).toBe("chaud");
  });

  it("tints a forecast frost cold and wind or storm as a warning", () => {
    expect(etatPlante(plante(["gel_prevu"], ["gel prévu"])).teinte).toBe("froid");
    expect(etatPlante(plante(["vent_fort"], ["vent fort"])).teinte).toBe("chaud");
    expect(etatPlante(plante(["orage_grele"], ["orage ou grêle"])).teinte).toBe("chaud");
  });
});

describe("motDeclaration", () => {
  it("names the rentrée and the sortie", () => {
    expect(motDeclaration("rentree")).toBe("Rentrée");
    expect(motDeclaration("sortie")).toBe("Sortie");
  });
});
