// API client: same-origin FastAPI (ADR 0003). Every call carries the
// bearer (the E1 PIN); a 401 purges the token and sends back to the gate.

import { lireToken, purgerToken } from "./auth";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T>(chemin: string, init?: RequestInit): Promise<T> {
  const token = lireToken();
  const reponse = await fetch(chemin, {
    ...init,
    headers: {
      ...(init?.headers ?? {}),
      ...(token !== null ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.body !== undefined ? { "Content-Type": "application/json" } : {}),
    },
  });
  if (reponse.status === 401) {
    purgerToken();
    // Full navigation, outside React: the API client has no router. The
    // hard reset re-runs the E1 gate from scratch - intended.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.href = "/connexion";
    throw new ApiError(401, "Unauthorized");
  }
  if (!reponse.ok) {
    let detail = `Erreur ${reponse.status}`;
    try {
      const corps = (await reponse.json()) as { detail?: unknown };
      if (typeof corps.detail === "string") detail = corps.detail;
    } catch {
      // keep the default message
    }
    throw new ApiError(reponse.status, detail);
  }
  if (reponse.status === 204) return undefined as T;
  return (await reponse.json()) as T;
}

/** An authenticated binary GET (an <img src> cannot carry the bearer). */
export async function apiBlob(chemin: string): Promise<Blob> {
  const token = lireToken();
  const reponse = await fetch(chemin, {
    headers: token !== null ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!reponse.ok) throw new ApiError(reponse.status, `Erreur ${reponse.status}`);
  return reponse.blob();
}

export function apiPost<T>(chemin: string, corps: unknown): Promise<T> {
  return apiFetch<T>(chemin, { method: "POST", body: JSON.stringify(corps) });
}

export function apiPut<T>(chemin: string, corps: unknown): Promise<T> {
  return apiFetch<T>(chemin, { method: "PUT", body: JSON.stringify(corps) });
}

export function apiDelete(chemin: string): Promise<void> {
  return apiFetch<void>(chemin, { method: "DELETE" });
}
