// Inventory search: matches the usage name, the Latin name, the species
// common name (from the Fiche espèce) and the room label. Accent- and
// case-insensitive; every word of the query must match somewhere.

export interface PlantRecherchable {
  nom: string;
  espece: string;
  piece: string;
  fiche: { nom_courant: string } | null;
}

export function normaliser(texte: string): string {
  return texte
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();
}

export function plantCorrespond(
  plante: PlantRecherchable,
  requete: string,
  libellePiece: (id: string) => string,
): boolean {
  const mots = normaliser(requete).split(/\s+/).filter(Boolean);
  if (mots.length === 0) return true;
  const foin = normaliser(
    [plante.nom, plante.espece, plante.fiche?.nom_courant ?? "", libellePiece(plante.piece)].join(" "),
  );
  return mots.every((mot) => foin.includes(mot));
}
