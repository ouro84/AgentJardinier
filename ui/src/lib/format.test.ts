// French formatting helpers: the vitest surface (pure functions, no DOM).

import { describe, expect, it } from "vitest";
import {
  ageCourt,
  cleJour,
  hoteUrl,
  hierSoir,
  ilYaNJours,
  jourRelatif,
  jourSemaine,
  joursDepuis,
  moisAnnee,
  nombreFr,
} from "./format";

describe("nombreFr", () => {
  it("formats with the French decimal comma", () => {
    expect(nombreFr(19.8)).toBe("19,8");
    expect(nombreFr(38)).toBe("38");
    expect(nombreFr(-2.4)).toBe("-2,4");
  });
});

describe("joursDepuis / ilYaNJours", () => {
  const maintenant = new Date("2026-11-20T12:00:00Z");

  it("counts whole days since an instant", () => {
    expect(joursDepuis("2026-11-20T06:00:00Z", maintenant)).toBe(0);
    expect(joursDepuis("2026-11-19T12:00:00Z", maintenant)).toBe(1);
    expect(joursDepuis("2026-11-08T12:00:00Z", maintenant)).toBe(12);
  });

  it("words the delay", () => {
    expect(ilYaNJours(0)).toBe("aujourd'hui");
    expect(ilYaNJours(1)).toBe("il y a 1 j");
    expect(ilYaNJours(6)).toBe("il y a 6 j");
  });
});

describe("ageCourt", () => {
  const maintenant = new Date("2026-11-20T12:00:00Z");

  it("speaks in minutes, hours then days", () => {
    expect(ageCourt("2026-11-20T11:45:00Z", maintenant)).toBe("15 min");
    expect(ageCourt("2026-11-20T09:00:00Z", maintenant)).toBe("3 h");
    expect(ageCourt("2026-11-17T12:00:00Z", maintenant)).toBe("3 j");
  });
});

describe("hierSoir", () => {
  it("yields yesterday evening at 20:00 local", () => {
    const now = new Date("2026-11-20T09:12:00Z");
    const attendu = new Date(now);
    attendu.setDate(attendu.getDate() - 1);
    attendu.setHours(20, 0, 0, 0);
    const d = new Date(hierSoir(now));
    expect(d.getTime()).toBe(attendu.getTime());
  });
});


describe("calendar day helpers", () => {
  it("reads YYYY-MM-DD as a local day", () => {
    expect(jourSemaine("2026-11-30")).toEqual({ nom: "Lun.", numero: "30" });
    expect(cleJour(new Date(2026, 10, 3))).toBe("2026-11-03");
  });

  it("says today and tomorrow in words", () => {
    const ref = new Date(2026, 10, 28, 21, 0);
    expect(jourRelatif("2026-11-28", ref)).toBe("aujourd'hui");
    expect(jourRelatif("2026-11-29", ref)).toBe("demain");
    expect(jourRelatif("2026-12-01", ref)).toBe("mardi 1");
  });
});

describe("moisAnnee", () => {
  it("names one month, or both when the week crosses", () => {
    expect(moisAnnee("2026-11-02", "2026-11-08")).toBe("Novembre 2026");
    expect(moisAnnee("2026-11-28", "2026-12-04")).toBe("Novembre – décembre 2026");
    expect(moisAnnee("2026-12-29", "2027-01-04")).toBe("Décembre 2026 – janvier 2027");
  });
});

describe("hoteUrl", () => {
  it("says a source by its site", () => {
    expect(hoteUrl("https://www.rhs.org.uk/plants/11192/details")).toBe("rhs.org.uk");
    expect(hoteUrl("https://plants.ces.ncsu.edu/plants/epipremnum-aureum/")).toBe("plants.ces.ncsu.edu");
    expect(hoteUrl("pas une url")).toBe("pas une url");
  });
});
