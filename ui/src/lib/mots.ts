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
};

export function motDeclaration(type: string): string {
  return MOTS_DECLARATIONS[type] ?? type.charAt(0).toUpperCase() + type.slice(1);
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

// L'encre du tampon selon le geste : l'arrosage à l'eau (vert), l'engrais
// à l'ocre, les gestes de structure (rempotage, taille, bouturage) à
// l'encre pleine. Trois encres, une grille.
export function classeTampon(type: string): string {
  if (type === "arrosage") return "tampon--vert";
  if (type === "engrais") return "tampon--ocre";
  return "tampon";
}
