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
