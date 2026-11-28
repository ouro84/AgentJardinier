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

// Tampon : la date courte française d'une Déclaration (16/11).
export function dateFrancaise(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "2-digit",
  }).format(d);
}

// Une date d'acquisition (YYYY-MM-DD) dite en français, sans décalage.
export function dateAcquisitionFr(iso: string): string {
  const morceaux = iso.split("-");
  if (morceaux.length !== 3) return iso;
  return `${morceaux[2]}/${morceaux[1]}/${morceaux[0]}`;
}

// La saison courante (relevé de saison du folio, dérivée du mois).
export function saisonCourte(now: Date = new Date()): string {
  const mois = now.getMonth() + 1;
  if (mois <= 2 || mois === 12) return "hiver";
  if (mois <= 5) return "printemps";
  if (mois <= 8) return "été";
  return "automne";
}

// Calendar dates (YYYY-MM-DD) read as local calendar days, no UTC shift.
function jourLocal(iso: string): Date {
  const [a, m, j] = iso.split("-").map(Number);
  return new Date(a ?? 1970, (m ?? 1) - 1, j ?? 1);
}

export function cleJour(d: Date = new Date()): string {
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const j = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${j}`;
}

// "lun." / "30" for the week grid.
export function jourSemaine(iso: string): { nom: string; numero: string } {
  const d = jourLocal(iso);
  const nom = new Intl.DateTimeFormat("fr-FR", { weekday: "short" }).format(d);
  return { nom: nom.charAt(0).toUpperCase() + nom.slice(1), numero: String(d.getDate()) };
}

// "aujourd'hui", "demain", else "lundi 30".
export function jourRelatif(iso: string, aujourdhui: Date = new Date()): string {
  const ecart = Math.round(
    (jourLocal(iso).getTime() - jourLocal(cleJour(aujourdhui)).getTime()) / 86_400_000,
  );
  if (ecart === 0) return "aujourd'hui";
  if (ecart === 1) return "demain";
  return new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric" }).format(jourLocal(iso));
}

// "Novembre 2026", or "Novembre – décembre 2026" when the range crosses a month.
export function moisAnnee(debut: string, fin?: string): string {
  const a = jourLocal(debut);
  const b = fin !== undefined ? jourLocal(fin) : a;
  const mois = (d: Date) => new Intl.DateTimeFormat("fr-FR", { month: "long" }).format(d);
  let texte: string;
  if (a.getMonth() === b.getMonth() && a.getFullYear() === b.getFullYear()) {
    texte = `${mois(a)} ${a.getFullYear()}`;
  } else if (a.getFullYear() === b.getFullYear()) {
    texte = `${mois(a)} – ${mois(b)} ${a.getFullYear()}`;
  } else {
    texte = `${mois(a)} ${a.getFullYear()} – ${mois(b)} ${b.getFullYear()}`;
  }
  return texte.charAt(0).toUpperCase() + texte.slice(1);
}
