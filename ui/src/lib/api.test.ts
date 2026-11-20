// The auth store and the API client against stubbed browser globals:
// localStorage + location + fetch. Zero network (repo law).

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiFetch, ApiError } from "./api";
import { estAuthentifie, lireToken, memoriserToken, purgerToken } from "./auth";

const memoire = new Map<string, string>();

beforeEach(() => {
  memoire.clear();
  vi.stubGlobal("window", {
    location: { href: "" },
    localStorage: {
      getItem: (cle: string) => memoire.get(cle) ?? null,
      setItem: (cle: string, valeur: string) => void memoire.set(cle, valeur),
      removeItem: (cle: string) => void memoire.delete(cle),
    },
  });
  vi.stubGlobal("location", { href: "" });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("auth store", () => {
  it("remembers, reads and purges the token", () => {
    expect(estAuthentifie()).toBe(false);
    memoriserToken("1234");
    expect(lireToken()).toBe("1234");
    expect(estAuthentifie()).toBe(true);
    purgerToken();
    expect(estAuthentifie()).toBe(false);
  });
});

describe("apiFetch", () => {
  it("sends the bearer from the store", async () => {
    memoriserToken("1234");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await apiFetch("/inventory");
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer 1234");
  });

  it("purges the token and redirects on 401", async () => {
    memoriserToken("1234");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("{}", { status: 401 })),
    );
    await expect(apiFetch("/inventory")).rejects.toBeInstanceOf(ApiError);
    expect(estAuthentifie()).toBe(false);
    expect(window.location.href).toBe("/connexion");
  });

  it("surfaces the API detail on other errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Duplicate plant nom" }), {
          status: 409,
        }),
      ),
    );
    const erreur = await apiFetch("/inventory/plants").catch(
      (e: unknown) => e as ApiError,
    );
    expect(erreur).toBeInstanceOf(ApiError);
    expect((erreur as ApiError).message).toBe("Duplicate plant nom");
    expect((erreur as ApiError).status).toBe(409);
  });

  it("returns undefined on 204 without parsing a body", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status: 204 })),
    );
    await expect(apiFetch("/inventory/plants/x", { method: "DELETE" })).resolves.toBeUndefined();
  });
});
