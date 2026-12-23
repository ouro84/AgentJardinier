// E4 hardening (impeccable harden, 2026-11-29): checks before sending and
// French, field-anchored messages for the API refusals.

import { describe, expect, it } from "vitest";
import { ApiError } from "./api";
import { erreurApi, lireNombre, validerPlante } from "./validation";

const vide = { air_sec: "", air_humide: "", froid: "", chaud: "" };

describe("lireNombre", () => {
  it("reads French and dotted decimals, empty means inherited", () => {
    expect(lireNombre("40")).toEqual({ valeur: 40, invalide: false });
    expect(lireNombre(" 12,5 ")).toEqual({ valeur: 12.5, invalide: false });
    expect(lireNombre("")).toEqual({ valeur: undefined, invalide: false });
  });

  it("flags text that is not a number instead of dropping it", () => {
    expect(lireNombre("quarante")).toEqual({ valeur: undefined, invalide: true });
  });
});

describe("validerPlante", () => {
  it("accepts a named plant with inherited thresholds", () => {
    expect(validerPlante({ nom: "Ficus", seuils: vide, humiditeCible: "" }, ["Croton"])).toEqual({});
  });

  it("asks for a name", () => {
    expect(validerPlante({ nom: "  ", seuils: vide, humiditeCible: "" }, []).nom).toBe(
      "Donne un nom à la plante.",
    );
  });

  it("refuses a name already used, whatever the case", () => {
    const erreurs = validerPlante({ nom: "croton ", seuils: vide, humiditeCible: "" }, ["Croton"]);
    expect(erreurs.nom).toMatch(/^Une plante porte déjà ce nom/);
  });

  it("flags a threshold that is not a number", () => {
    const erreurs = validerPlante(
      { nom: "Ficus", seuils: { ...vide, froid: "dix" }, humiditeCible: "beaucoup" },
      [],
    );
    expect(erreurs.froid).toBe("Indique un nombre, par exemple 12.");
    expect(erreurs.humidite_cible).toBe("Indique un nombre, par exemple 65.");
  });

  it("requires air humide above air sec when both are set", () => {
    const erreurs = validerPlante(
      { nom: "Ficus", seuils: { ...vide, air_sec: "60", air_humide: "50" }, humiditeCible: "" },
      [],
    );
    expect(erreurs.air_humide).toBe("Doit dépasser le seuil Air sec (60).");
  });

  it("requires chaud above froid when both are set", () => {
    const erreurs = validerPlante(
      { nom: "Ficus", seuils: { ...vide, froid: "20", chaud: "20" }, humiditeCible: "" },
      [],
    );
    expect(erreurs.chaud).toBe("Doit dépasser le seuil Froid (20).");
  });

  it("asks for the Zone of an outdoor room", () => {
    const sansZone = validerPlante({ nom: "Lavande", seuils: vide, humiditeCible: "", exterieure: true }, []);
    const zoneVide = validerPlante(
      { nom: "Lavande", seuils: vide, humiditeCible: "", exterieure: true, zone: "  " },
      [],
    );
    expect(sansZone.zone).toBe("Indique la zone du jardin.");
    expect(zoneVide.zone).toBe("Indique la zone du jardin.");
  });

  it("accepts an outdoor plant with its Zone, and never asks an indoor plant for one", () => {
    const dehors = validerPlante(
      { nom: "Lavande", seuils: vide, humiditeCible: "", exterieure: true, zone: "massif" },
      [],
    );
    expect(dehors).toEqual({});
    expect(
      validerPlante({ nom: "Pothos", seuils: vide, humiditeCible: "", exterieure: false, zone: "" }, []),
    ).toEqual({});
    expect(validerPlante({ nom: "Pothos", seuils: vide, humiditeCible: "" }, [])).toEqual({});
  });
});

describe("erreurApi", () => {
  it("anchors a duplicate name to the name field", () => {
    const e = new ApiError(409, "Duplicate plant nom (case-insensitive): ...");
    expect(erreurApi(e)).toEqual({
      champ: "nom",
      message: expect.stringMatching(/^Une plante porte déjà ce nom/),
    });
  });

  it("anchors the threshold relations to their field", () => {
    expect(erreurApi(new ApiError(422, "plants[6].exigences: air_sec must be below air_humide")).champ).toBe(
      "air_humide",
    );
    expect(erreurApi(new ApiError(422, "plants[6].exigences: froid must be below chaud")).champ).toBe("chaud");
  });

  it("never shows a raw English detail", () => {
    const autre = erreurApi(new ApiError(422, "plants[6].groupe must be a non-empty string"));
    expect(autre.champ).toBeUndefined();
    expect(autre.message).toBe("Une valeur est refusée par l'Inventaire. Vérifie les champs et réessaie.");
    expect(erreurApi(new ApiError(503, "Inventory write surface unavailable")).message).toBe(
      "L'Inventaire n'est pas disponible pour l'instant. Réessaie dans un moment.",
    );
    expect(erreurApi(new ApiError(404, "Unknown plant")).message).toBe("Cette plante n'est plus dans l'Inventaire.");
  });

  it("explains why the last plant cannot be removed", () => {
    expect(erreurApi(new ApiError(422, "The inventory must keep at least one plant.")).message).toBe(
      "L'Inventaire doit garder au moins une plante.",
    );
  });

  it("explains a network failure", () => {
    expect(erreurApi(new TypeError("Failed to fetch")).message).toBe(
      "L'app ne répond pas. Vérifie ton accès tailnet, puis réessaie.",
    );
  });
});
