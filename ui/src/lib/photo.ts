// A plant photo brought down to 1024 px on its long side, as a JPEG data URL:
// the only form in which a photo leaves the browser (never stored, PRD P8).

import { dimensionsReduites } from "./ajout";

export async function photoReduite(fichier: File): Promise<string> {
  const image = await createImageBitmap(fichier, { imageOrientation: "from-image" });
  const { largeur, hauteur } = dimensionsReduites(image.width, image.height);
  const toile = document.createElement("canvas");
  toile.width = largeur;
  toile.height = hauteur;
  const contexte = toile.getContext("2d");
  if (contexte === null) throw new Error("canvas");
  contexte.drawImage(image, 0, 0, largeur, hauteur);
  image.close();
  return toile.toDataURL("image/jpeg", 0.85);
}
