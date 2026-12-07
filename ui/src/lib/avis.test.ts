import { describe, expect, it } from "vitest";
import { ApiError } from "./api";
import { base64Seul, blocsAvis, messageErreurAvis, motCertitude } from "./avis";

describe("blocsAvis", () => {
  it("cuts the text at the three titles", () => {
    const blocs = blocsAvis(
      "Ce que dit la fiche\nSubstrat sec sur 2-3 cm.\n\nCe que je vois\nBords bruns.\nTaches claires.\nCe que je te propose\nObserve encore.",
    );
    expect(blocs.map((b) => b.titre)).toEqual(["Ce que dit la fiche", "Ce que je vois", "Ce que je te propose"]);
    expect(blocs[1].lignes).toEqual(["Bords bruns.", "Taches claires."]);
  });

  it("tolerates markdown and a trailing colon around a title", () => {
    const blocs = blocsAvis("**Ce que je vois :**\nBords bruns.");
    expect(blocs).toEqual([{ titre: "Ce que je vois", lignes: ["Bords bruns."] }]);
  });

  it("keeps text before any title under a null title", () => {
    const blocs = blocsAvis("Je n'ai pas pu lire la photo.\nCe que dit la fiche\nSec.");
    expect(blocs[0]).toEqual({ titre: null, lignes: ["Je n'ai pas pu lire la photo."] });
  });

  it("returns a single untitled block for a fixed message", () => {
    expect(blocsAvis("Contacte le centre antipoison.")).toEqual([
      { titre: null, lignes: ["Contacte le centre antipoison."] },
    ]);
  });
});

describe("motCertitude", () => {
  it("says the incertain case out loud", () => {
    expect(motCertitude("incertain")).toContain("ne tranche pas");
    expect(motCertitude(null)).toBeNull();
  });
});

describe("messageErreurAvis", () => {
  it("maps the statuses of POST /avis to a sentence for Arnaud", () => {
    expect(messageErreurAvis(new ApiError(409, "x"))).toContain("nouveau fil");
    expect(messageErreurAvis(new ApiError(429, "x"))).toContain("Plafond");
    expect(messageErreurAvis(new ApiError(503, "x"))).toContain("indisponible");
    expect(messageErreurAvis(new ApiError(413, "x"))).toContain("trop lourde");
    expect(messageErreurAvis(new TypeError("fetch"))).toContain("tailnet");
    expect(messageErreurAvis(new Error("boom"))).toContain("Réessaie");
  });
});

describe("base64Seul", () => {
  it("drops the data URL prefix", () => {
    expect(base64Seul("data:image/jpeg;base64,QUJD")).toBe("QUJD");
    expect(base64Seul("QUJD")).toBe("QUJD");
  });
});
