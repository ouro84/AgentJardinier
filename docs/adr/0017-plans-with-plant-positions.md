---
status: accepted
---

# Plans de la maison et du jardin : formes éditables et position des plantes

> Acceptée par Arnaud le 2026-12-09 (grilling de la vue « plan »). Précise l'ADR 0013 (le registre
> des Pièces) et l'ADR 0014 (Pièces extérieures et Zones) sans les contredire : elle lève le
> « hors périmètre » de l'ADR 0014 (« le plan de la maison et du jardin avec la position des
> plantes n'est pas traité ici »). Les « Précisions de mise en œuvre » en fin de document sont à
> relire.

Arnaud suit désormais des plantes dedans et dehors. Décision : **une vue « Plan » dans l'app, avec
deux plans (intérieur et extérieur), où chaque plante est posée à sa place**. C'est une vue pour
l'humain : elle ne change ni la Boucle, ni les États, ni les Conseils.

## Règles

- **Deux plans, un niveau chacun** : `interieur` et `exterieur`. Pas d'étages.
- **Source des plans** : Arnaud fournit une image par plan lors d'une session Claude, qui la traduit
  en formes simples (pièces, zones, murs). L'image n'est jamais stockée ni affichée en fond : le
  plan est rendu en SVG à partir des formes.
- **Formes** : la géométrie vit dans `config/plans.yaml` (rectangles ou polygones, coordonnées dans
  le repère du plan). Une forme de pièce ou de zone porte l'id de `rooms.yaml` ; un mur ou un décor
  n'en porte pas. Une forme porte un drapeau `masque`.
- **Repère des plans** : chaque plan a son propre repère (x vers la droite, y vers le bas, de 0 à
  `largeur` et `hauteur`), celui de l'image dont il est tiré. Le repère intérieur n'est pas celui des
  `x`/`y` de `rooms.yaml` (position du capteur sur un autre rendu du plan, qui sert à l'estimation
  du climat) : les deux ne se mélangent pas. Chaque plan porte `nord`, la direction du nord en
  degrés dans le sens horaire depuis le haut, pour afficher une rose des vents : 315 sur le plan
  intérieur (son haut est au nord-est, comme dans `rooms.yaml`), 0 sur le plan extérieur.
- **Position d'une plante** : champ optionnel `position` de l'Inventaire, `{x, y}` en pourcentage
  de la boîte englobante du plan (0 à 100), donc indépendant de la taille d'affichage. Une plante
  sans position est « à placer ». La position est de la donnée d'Inventaire : elle s'écrit par le
  même chemin que le pot ou la pièce (ADR 0007), pas par un fichier à part.
- **Lien avec la Pièce et la Zone** : poser une plante dans une forme de pièce ou de zone change sa
  pièce (ou sa zone) comme le fait une Déclaration `rentree` ou `sortie` (ADR 0014) : même code
  (`movement.py`), même trace dans les Déclarations. La Zone reste la seule référence de climat de
  la plante : la position est de l'affichage, jamais une entrée d'une règle.
- **Pastilles** : une pastille par plante, colorée selon son État (OK, à surveiller, alerte), nom au
  toucher, clic qui ouvre la fiche existante. Pas d'image d'espèce sur le plan.
- **Vue de gestion** : on y place et déplace les plantes (glisser-déposer, bac « à placer ») et on
  y édite les formes : créer, modifier, supprimer, renommer, masquer.
  - Créer une forme crée une Pièce estimée (plan intérieur) ou une Zone d'une Pièce extérieure
    (plan extérieur), sans thermostat ni mesure. Ses `x`/`y` pour l'estimation du climat se déduisent du
    centre de sa forme, converti dans le repère de `rooms.yaml` (voir « Précisions »), et elle n'a pas
    de fenêtres. Le rattachement d'un
    thermostat Airzone reste manuel.
  - **Masquer** est visuel : la forme disparaît du plan, la pièce ou la zone et ses plantes restent
    dans les données ; les plantes qui n'ont plus de forme visible passent dans « à placer ».
  - Supprimer une forme n'est permis que si la pièce ou la zone n'a plus de plante.
- **Mobile d'abord** : glisser au doigt, zoom et déplacement du plan, bureau en bonus.
- **Agent** : Hermes ne connaît pas les positions. Aucun nouveau tool MCP (l'ADR 0004 reste à 13).
  Lecture, puis écriture, pourront s'ajouter par une décision ultérieure.

## Précisions de mise en œuvre (à relire)

- **`rooms.yaml` reste écrit à la main.** Il est annoté, lu au démarrage et il demande un
  redémarrage pour changer (ADR 0013 et 0014). Le réécrire depuis l'app effacerait ses commentaires
  et casserait cette règle. Les pièces et zones créées dans l'app vivent donc dans `plans.yaml`
  (sections `pieces` et `zones`, mêmes champs que `rooms.yaml`) et le registre des Pièces fusionne
  les deux fichiers à chaque écriture, sans redémarrage. Un id ne peut figurer que dans un seul des
  deux fichiers ; en cas de doublon, le démarrage échoue avec un message clair.
- **Placer** : `PUT /inventory/plants/{id}/position` (`plan`, `x`, `y` en %) et `DELETE` du même
  chemin. Le serveur décide : la dernière forme de pièce ou de zone visible sous le point (le décor
  n'est jamais un lieu) donne la pièce ou la zone de la plante. Poser une plante dans une autre pièce
  (ou une autre zone du jardin) change sa pièce (sa zone) comme le formulaire d'édition, sans
  Déclaration. Sortir ou rentrer une plante n'est pas un placement : un point de l'autre côté est
  refusé et renvoie vers les Déclarations `sortie` et `rentree`, qui effacent la position. Éditer la
  plante par le formulaire garde sa position tant que sa pièce et sa zone ne changent pas.
- **Gestes** : au toucher, on choisit une plante dans le bac puis on touche le plan pour la poser ;
  on déplace une plante déjà posée en glissant sa pastille. Le glisser-déposer depuis le bac n'existe
  pas (le glisser natif ne marche pas au doigt).
- **Formes** : `POST /plans/{plan}/formes`, `PUT` et `DELETE /plans/{plan}/formes/{id}`. Une pièce ou
  une zone dessinée existe aussitôt (le registre est rechargé à l'écriture, sans redémarrage) et le
  fichier est validé avant d'être remplacé : un dessin refusé ne change rien. Un id vient du nom
  (`Véranda` donne `veranda`, suffixé s'il existe déjà).
- **Pièces et zones de `rooms.yaml`** : elles ne se modifient pas depuis l'app. Les renommer change
  seulement le nom sur le plan (un `label` sur la forme) ; leur exposition et leur abri se changent à
  la main. Seules celles créées dans l'app (`plans.yaml`) se renomment pour de bon, se règlent (abri,
  exposition) et disparaissent avec leur forme.
- **Supprimer** : refusé tant que des plantes vivent dans la pièce ou la zone. Supprimer la forme
  d'une pièce de `rooms.yaml` retire la forme seulement : la pièce reste.
- **Repère converti** : `x`/`y` d'une pièce créée = centre de sa forme, converti par un ajustement
  aux moindres carrés (une échelle, un décalage, pas de rotation) sur les pièces écrites à la main
  qui ont une forme. Il est recalculé à chaque création, jamais stocké, et n'est précis qu'à environ
  une pièce près (les capteurs ne sont pas au centre des pièces). Sans au moins deux pièces de
  référence, on garde le centre en unités du plan.
- **`plans.yaml` est écrit par l'app** : son en-tête est remplacé par un en-tête canonique à la
  première écriture ; les commentaires libres n'y survivent pas.
- **Gestes** : on déplace une forme en la glissant, on la remodèle en glissant ses points, on ajoute
  un point au milieu de la plus longue arête (« Ajouter un point ») et on en retire un en le
  choisissant. Une forme neuve naît en carré au centre du plan.
- **Écriture** : même mécanique que l'Inventaire (`inventory_writer.py`) : validation en mémoire,
  puis remplacement atomique du fichier, puis échange de l'objet en mémoire. `config/` est déjà
  inscriptible. Aucune écriture vers `rooms.yaml`, `thresholds.yaml` ni `calendar.yaml`.
- **Sauvegarde** : `plans.yaml` est de la donnée d'usage comme `inventory.yaml` : à sauvegarder au
  déploiement sur le KNAS (le tarball exclut `config/`).

## Découpage

1. **Docs** : cet ADR et l'entrée « Plan » du glossaire.
2. **Modèle des plans** : `plans.yaml` (formes, pièces et zones créées), chargeur validé, fusion
   dans le registre des Pièces, endpoint de lecture. Dépend des deux images d'Arnaud pour poser
   les formes de départ.
3. **Vue Plan en lecture** : onglet Plan, rendu SVG, bascule intérieur ou extérieur, zoom et
   déplacement tactiles, pastilles d'État, fiche au clic. Les plantes sans position sont « à placer ».
4. **Position des plantes** : champ `position` dans l'Inventaire (modèle, writer, endpoint),
   glisser-déposer, bac « à placer », changement de pièce ou de zone en traversant une forme.
5. **Éditeur de formes** : créer, déplacer, redimensionner, supprimer, renommer, masquer ; création
   de la pièce estimée ou de la zone derrière.

Chaque PR garde l'app utilisable : la 3 s'ouvre sans positions, la 4 sans éditeur.

## Risques assumés

- L'éditeur de formes est le gros morceau : formes libres au doigt sur mobile, validation d'un
  polygone, chevauchements. Si la 5 s'enlise, la 4 suffit à rendre la vue utile (plans fixes).
- Les deux repères (plan et `rooms.yaml`) diffèrent : la conversion d'une pièce créée est
  approximative. Recaler les `x`/`y` de `rooms.yaml` sur le plan serait plus propre mais changerait
  les estimations de climat actuelles : non fait.
- Une pièce estimée créée sans fenêtres reçoit un climat sans terme d'ensoleillement : moins fidèle
  qu'une pièce déclarée à la main dans `rooms.yaml`.
- Poser une plante dans la mauvaise forme la change de pièce, donc de climat, donc de conseil. Le
  changement passe par la même trace de Déclaration que la rentrée et la sortie, donc il se relit.
