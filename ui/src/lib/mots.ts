// Les mots du glossaire pour les types enregistrés en base (les valeurs
// `type` des tables sont des clés ; l'UI les dit en français).

export const MOTS_SOLLIICATIONS: Record<string, string> = {
  alerte_etat: "Alerte",
  retard: "Retard d'entretien",
  consigne_meteo: "Consigne météo",
  guidance: "Guidance saisonnière",
  recap: "Récap hebdo",
};

export function motSollicitation(type: string): string {
  return MOTS_SOLLIICATIONS[type] ?? type;
}

const MOTS_DECLARATIONS: Record<string, string> = {
  arrosage: "Arrosage",
  rempotage: "Rempotage",
  taille: "Taille",
  bouturage: "Bouturage",
  engrais: "Engrais",
  rentree: "Rentrée",
  sortie: "Sortie",
};

export function motDeclaration(type: string): string {
  return MOTS_DECLARATIONS[type] ?? type.charAt(0).toUpperCase() + type.slice(1);
}

// Les catégories du Relevé lumière (M4, #20), dites en français.
const MOTS_LUMIERE: Record<string, string> = {
  sombre: "Pièce sombre",
  naturelle: "Lumière naturelle",
  artificielle: "Lumière artificielle",
  indisponible: "Relevé indisponible",
};

export function motLumiere(lumiere: string): string {
  return MOTS_LUMIERE[lumiere] ?? lumiere;
}

// The confirmation toast after the E4 form redirects to the plant page
// (impeccable adapt, 2026-11-29); the marker travels in the query string.
const MOTS_ENREGISTREMENT: Record<string, string> = {
  ajoutee: "Plante ajoutée à l'Inventaire",
  modifiee: "Modifications enregistrées",
};

export function motEnregistrement(marqueur: string | null): string | null {
  return marqueur === null ? null : (MOTS_ENREGISTREMENT[marqueur] ?? null);
}

export function majuscule(mot: string): string {
  return mot.charAt(0).toUpperCase() + mot.slice(1);
}

// Les matières de pot : slugs YAML, mots français à l'écran (Q13).
const MATIERES_POT: Record<string, string> = {
  terracotta: "terre cuite",
  ceramique: "céramique",
  plastique: "plastique",
  reserve_eau: "réserve d'eau",
};

export function motMatiere(slug: string): string {
  return MATIERES_POT[slug] ?? slug;
}

export const MATIERES_POT_CHOICES: { valeur: string; libelle: string }[] = [
  { valeur: "terracotta", libelle: "Terre cuite" },
  { valeur: "ceramique", libelle: "Céramique" },
  { valeur: "plastique", libelle: "Plastique" },
  { valeur: "reserve_eau", libelle: "Réserve d'eau" },
];
