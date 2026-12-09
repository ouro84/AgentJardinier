---
status: accepted
---

# Illustrations d'espèces : générées une fois par espèce, deux styles, stockées sur le volume

> Acceptée par Arnaud le 2026-12-09 (grilling du 2026-12-08, essais de style et de modèle du
> 2026-12-09). Précise `DESIGN.md` (« pas d'illustration raster depuis un CDN ») sans le contredire :
> les images viennent de notre propre volume.

Le dessin SVG de l'app (cinq espèces dessinées, une silhouette générique pour les autres) ne
distingue pas les plantes. Décision : **une illustration par espèce, générée par un modèle d'images,
dans deux styles (aquarelle d'apothicaire et photo de studio)**. Arnaud n'a pas tranché entre les
deux après les essais : l'app génère toujours les deux et chaque appareil choisit.

## Règles

- **Modèle** : Cloudflare Workers AI, `flux-2-klein-4b` (retenu après comparaison de six modèles
  texte vers image : environ 26 neurones l'image, soit des centaines d'images par jour dans le
  quota gratuit de 10 000 neurones). Variables optionnelles `CLOUDFLARE_ACCOUNT_ID` et
  `CLOUDFLARE_API_TOKEN` (jeton dédié, limité à Workers AI) ; absentes, l'app garde le SVG.
- **Format** : 768×432 (16:9) avec la plante dans le tiers central du cadre, pour la tuile
  rectangulaire du bureau et son recadrage carré sur mobile.
- **Une image par espèce** (clé = binôme normalisé), générée à l'ajout de la première plante de
  l'espèce et au démarrage pour les espèces sans image. Stockage : `data/illustrations/`, jamais
  dans le dépôt.
- **Jamais bloquant** : l'écriture d'une plante met seulement l'espèce en file ; un fil de fond
  génère, réessaie avec un délai croissant (30 s, 2 min, 10 min) et reprend toutes les heures les
  espèces encore sans image. Une erreur de quota arrête la tentative (retour du quota à
  00:00 UTC).
- **Repli** : tant qu'aucune image n'existe, l'UI affiche le SVG actuel. Le bouton « Régénérer
  l'illustration » (fiche plante) supprime les deux images de l'espèce et relance la génération.
- **Style par appareil** : le choix aquarelle ou photo vit dans le navigateur (`localStorage`), pas
  sur le serveur.
- **État de la plante** : l'image est fixe ; l'État reste porté par la pastille de la carte. La
  teinte de feuille ne vit plus que dans le SVG de repli.
