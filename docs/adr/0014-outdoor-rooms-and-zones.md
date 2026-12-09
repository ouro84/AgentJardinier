---
status: accepted
---

# Plantes d'extérieur : Pièces extérieures, Zones et rentrée

> Acceptée par Arnaud le 2026-12-08 (grilling de l'issue #123, jalon M6). Précise l'ADR 0013 (le
> registre des Pièces) et l'ADR 0008 (précédence des seuils espèce > pièce > défaut) sans les
> modifier. Les prévisions météo qu'elle suppose relèvent de l'ADR 0015.

Le principe directeur n°2 du PRD vise les plantes d'intérieur « d'abord, extérieures ensuite ».
Décision : **réutiliser la Boucle telle quelle** en lui donnant des lieux extérieurs, plutôt que
d'inventer un second moteur. Arnaud a des plantes dehors (pot et pleine terre) ; l'agent doit les
suivre avec le même Inventaire, les mêmes États, les mêmes Conseils et les mêmes Sollicitations.

## Règles

- **Pièce extérieure** : une entrée de `config/rooms.yaml` marquée `exterieur: true` (id en
  snake_case, jamais un `entity_id`). Son climat n'est ni mesuré ni estimé depuis les pièces : il
  vient de la Source météo (`weather.forecast_maison`), température courante comprise. Elle n'a ni
  position `x`/`y` ni fenêtres. Le registre reste lu au démarrage.
- **Zone** : un sous-découpage d'une Pièce extérieure, déclaré dans `rooms.yaml` sous sa pièce
  (`zones:`). Une Zone porte : un id, un libellé, une exposition (texte), un abri (`decouvert`,
  `abrite` ou `sous_abri`) et un décalage de température `decalage_degc` (défaut 0). La plante
  référence sa Zone ; la Pièce se déduit de la Zone.
  - Le décalage s'ajoute à la température courante et aux températures prévues vues par la
    plante dans cette Zone (positif : plus chaud que la météo, par exemple près d'un mur exposé au
    sud). Il est **non calibré** : aucune mesure locale n'existe. Les valeurs sont posées à la main
    par Arnaud en fin d'issue #123 ; 0 désactive le terme.
  - `sous_abri` : la pluie ne compte pas pour cette Zone (voir « Pluie »).
- **Inventaire** : champs optionnels `zone`, `mode` (`pot` ou `pleine_terre`), `hivernage`
  (`rentrer`, `proteger` ou `dehors`, avec `piece_hiver` quand c'est `rentrer`), `arrosage_exterieur`
  (texte, descriptif, jamais lu par une règle) et `fragile_vent` (booléen, `false` par défaut). Une
  plante d'une Pièce extérieure doit avoir une `zone` ; une plante d'une pièce d'intérieur ne peut
  pas en avoir. Seuils d'espèce : la rusticité est `exigences.froid` (précédence inchangée).
  *Amendement du 2026-12-09* : la méthode des fiches interdisait ce seuil (écrite pour l'intérieur),
  et les premières fiches extérieures sont sorties sans `froid` ni conduite hivernale. La méthode
  l'autorise désormais pour une espèce de plein air (minimum supporté dehors, borne prudente) et
  la fiche gagne une rubrique texte `hivernage` (rusticité, conduite l'hiver), affichée sur la fiche
  plante. L'`hivernage` de l'Inventaire reste une déclaration d'Arnaud : la fiche ne le fixe pas.
- **États** : les États `air_sec` et `air_humide` n'existent pas pour une Pièce extérieure (dehors,
  une humidité de 35 % ou de 90 % est normale). `froid` et `chaud` s'appliquent par espèce à la
  température courante de la Zone. Trois États s'y ajoutent, calculés sur les prévisions
  (ADR 0015) : `gel_prevu`, `vent_fort` et `orage_grele`.
- **Gel prévu** : un minimum prévu dans les 48 h inférieur au seuil `froid` de l'espèce. L'alerte
  dit où rentrer la plante (`piece_hiver`) quand elle est en pot et que l'hivernage est `rentrer`,
  sinon comment la protéger.
- **Vent et orage** : `vent_fort` (vent prévu ou courant supérieur à `meteo.vent_fort_kmh`, 50 par
  défaut dans les 24 h) et `orage_grele` (condition `hail`, `lightning` ou `lightning-rainy`
  prévue dans les 24 h) ne concernent que les plantes `fragile_vent`.
- **Pluie** : elle ne crée **jamais** de Déclaration. Elle repousse le conseil d'arrosage quand
  une pluie est observée dans les derniers jours (historique des snapshots) ou prévue dans les
  24 h, sauf pour une plante dont la Zone est `sous_abri`.
- **Rentrée et sortie** : deux Déclarations, `rentree` et `sortie`, par `declare_care` (aucun
  nouveau tool MCP, l'ADR 0004 reste à 13) et par deux boutons de la fiche plante. La
  Déclaration porte la pièce d'arrivée (la Zone d'arrivée pour une sortie) et met l'Inventaire à
  jour : la plante change de pièce, donc de climat. L'historique de ses déplacements reste dans les
  Déclarations.
- **Seuils** : horizons et seuils météo dans `config/thresholds.yaml` (section `meteo`) :
  `gel_horizon_h` 48, `pluie_horizon_h` 24, `vent_horizon_h` 24, `vent_fort_kmh` 50.

## Précisions de mise en œuvre (PR du 2026-12-08, à relire)

- **Seuils par défaut dehors** : une Pièce extérieure sans override dans `thresholds.yaml` n'hérite
  pas des défauts d'intérieur (15 °C rendrait toute plante « froid » tout l'hiver) : `froid` vaut
  `meteo.gel` et `chaud` vaut `meteo.canicule`. Le seuil d'espèce garde la précédence.
- **Clés en plus** : `meteo.pluie_mm` (1 mm), cumul minimal qui compte comme pluie ;
  `meteo.pluie_observee_h` (48 h, 1 à 168), « derniers jours » de la règle de pluie. Une pluie observée
  est un snapshot météo à l'état `rainy`, `pouring`, `lightning-rainy` ou `snowy-rainy` ; le polling
  en garde la dernière occurrence (7 jours max) dans le résumé de prévision. Les horizons et
  `vent_fort_kmh` sont lus au démarrage et passés au polling : un changement exige un redémarrage.
- **Alertes** : les États sur prévisions sortent en Sollicitations `alerte_etat` (même type, même
  Journal, même UI), une clé par (plante, État). Une plante en `hivernage: dehors` garde l'État
  `gel_prevu` sur sa fiche mais ne reçoit pas de push de gel.
- **Gel de vitrage** : la consigne globale « gel dehors » ne cite pas les plantes d'extérieur parmi
  les plantes sensibles au froid du vitrage.
- **Prévision périmée** : un résumé de plus de 3 h de retard sur la météo est ignoré (l'appel
  `get_forecasts` échoue depuis un moment) ; jamais de prévision devinée.

## Hors périmètre

Le plan de la maison et du jardin avec la position des plantes n'est pas traité ici : la Zone est
un sous-découpage nommé, sans coordonnées.

## Risques assumés

- Le décalage de température par Zone n'est pas calibré : une valeur fausse peut déclencher une
  fausse alerte gel ou en manquer une.
- Les Sollicitations extérieures entrent dans le Journal de pertinence dès le déploiement (décision
  d'Arnaud, sans attendre le verdict de #23) : le critère S1 (≥ 90 % de Sollicitations pertinentes,
  ADR 0010) en pâtirait si elles sont mal notées. À surveiller dans le Journal et aux Bilans
  intermédiaires ; au pire, repasser les alertes extérieures en « conseils seulement ».
