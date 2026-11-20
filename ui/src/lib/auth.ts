// E1 auth (M3 grilling Q2): the PIN IS the API bearer token - one secret
// total (issue #18). Stored in localStorage after one successful call
// against an authenticated endpoint; any 401 purges it and the gate sends
// back to /connexion. "Expiration" = manual rotation of the secret.

const CLE_TOKEN = "agentjardinier.bearer";

export function lireToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(CLE_TOKEN);
}

export function memoriserToken(token: string): void {
  window.localStorage.setItem(CLE_TOKEN, token);
}

export function purgerToken(): void {
  window.localStorage.removeItem(CLE_TOKEN);
}

export function estAuthentifie(): boolean {
  return lireToken() !== null && lireToken() !== "";
}
