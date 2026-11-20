// French formatting helpers: the vitest surface (pure functions, no DOM).

import { describe, expect, it } from "vitest";
import { ageCourt, hierSoir, ilYaNJours, joursDepuis, nombreFr } from "./format";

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
