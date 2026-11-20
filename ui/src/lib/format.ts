// French display formatting: dates, "il y a N j", decimal commas.
// Pure functions - the vitest surface (zéro réseau, fixtures locales).

export function nombreFr(valeur: number): string {
  return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(valeur);
}

export function dateCourte(iso: string): string {
  const d = new Date(iso);
  return new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "2-digit" }).format(d);
}

export function heureCourte(iso: string): string {
  const d = new Date(iso);
  return new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(d);
}

export function joursDepuis(iso: string, maintenant: Date = new Date()): number {
  const d = new Date(iso);
  const ms = maintenant.getTime() - d.getTime();
  return Math.max(Math.floor(ms / 86_400_000), 0);
}

export function ilYaNJours(jours: number): string {
  if (jours <= 0) return "aujourd'hui";
  if (jours === 1) return "il y a 1 j";
  return `il y a ${jours} j`;
}

export function ageCourt(iso: string, maintenant: Date = new Date()): string {
  const minutes = Math.max(Math.floor((maintenant.getTime() - new Date(iso).getTime()) / 60_000), 0);
  if (minutes < 60) return `${minutes} min`;
  const heures = Math.floor(minutes / 60);
  if (heures < 24) return `${heures} h`;
  return `${Math.floor(heures / 24)} j`;
}

export function ilYAgoPourDeclaration(date: string | null | undefined): string | null {
  if (date === null || date === undefined || date === "") return null;
  return ilYaNJours(joursDepuis(date));
}

export function hierSoir(now: Date = new Date()): string {
  const d = new Date(now);
  d.setDate(d.getDate() - 1);
  d.setHours(20, 0, 0, 0);
  return d.toISOString();
}
