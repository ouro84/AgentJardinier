// Add-form draft (impeccable adapt, 2026-11-29): kept in sessionStorage so
// a tab reload or an app switch on the phone does not lose the typing. A
// per-viewer convenience only: storage may be missing or throw, every
// access is guarded and the form works without it.

export interface StockageMin {
  getItem(cle: string): string | null;
  setItem(cle: string, valeur: string): void;
  removeItem(cle: string): void;
}

const CLE = "agentjardinier.brouillon.nouvelle";

export function stockageSession(): StockageMin | null {
  try {
    return typeof window === "undefined" ? null : window.sessionStorage;
  } catch {
    return null;
  }
}

function vide(valeur: Record<string, unknown>): boolean {
  return Object.values(valeur).every((v) => {
    if (typeof v === "string") return v.trim() === "";
    if (v !== null && typeof v === "object") return vide(v as Record<string, unknown>);
    return v === null || v === undefined;
  });
}

export function lireBrouillon<T extends Record<string, unknown>>(stockage: StockageMin | null): T | null {
  if (stockage === null) return null;
  try {
    const brut = stockage.getItem(CLE);
    if (brut === null) return null;
    const valeur: unknown = JSON.parse(brut);
    return valeur !== null && typeof valeur === "object" ? (valeur as T) : null;
  } catch {
    return null;
  }
}

export function ecrireBrouillon(stockage: StockageMin | null, valeur: Record<string, unknown>): void {
  if (stockage === null) return;
  try {
    if (vide(valeur)) stockage.removeItem(CLE);
    else stockage.setItem(CLE, JSON.stringify(valeur));
  } catch {
    // Storage blocked or full: the draft is a convenience, the form goes on.
  }
}

export function effacerBrouillon(stockage: StockageMin | null): void {
  if (stockage === null) return;
  try {
    stockage.removeItem(CLE);
  } catch {
    // Same: nothing to recover.
  }
}
