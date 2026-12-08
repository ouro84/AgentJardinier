---
status: accepted
---

# Pièces sans thermostat : un climat estimé depuis les pièces mesurées

> Acceptée par Arnaud le 2026-12-08 (grilling du 2026-12-08). Précise l'ADR 0001 (le climat par
> pièce est la Source du mode dégradé) et l'ADR 0008 (précédence des seuils espèce > pièce >
> défaut) sans les modifier.

Jusqu'ici une **Pièce** était un thermostat Airzone : 4 pièces codées dans `sources.py`, et
l'Inventaire refusait toute autre pièce. Arnaud a des plantes dans d'autres pièces (cuisine, entrée,
cellier…) qui n'ont pas de thermostat. Décision : **séparer la pièce du capteur**. Une pièce sans
thermostat reçoit un climat **estimé** (température et humidité) à partir des pièces mesurées, et
la Boucle la traite comme les autres.

## Règles

- **Registre** : `config/rooms.yaml`, lu au démarrage avant les seuils et l'Inventaire, qui
  valident leurs clés de pièce contre lui. Une pièce mesurée a pour id son `entity_id` (SPEC fait
  loi : on n'invente jamais un `entity_id`) ; une pièce estimée a un id en snake_case. Fichier
  absent = aucune pièce estimée ; fichier invalide = arrêt au démarrage.
- **Géométrie** : positions `x`/`y` lues sur le plan fourni par Arnaud (pixels, l'échelle n'importe
  pas) et azimuts des murs vitrés. Le haut du plan est au nord-est. Le chauffage est au sol : aucune
  position de radiateur dans le modèle.
- **Modèle v1** : pondération par l'inverse de la distance (exposant 2) des pièces mesurées, pour
  la température et l'humidité ; pour la température seule, un terme d'ensoleillement
  `soleil_degc × (E_pièce − E_voisines)` où `E` est l'exposition au soleil par les fenêtres
  (azimuts et élévation de `sun.sun`, atténuée par la couverture nuageuse).
- **Dérivé, jamais stocké** : l'estimation se calcule à la lecture (`latest_with_estimates`), comme
  les États. Seuls l'azimut et l'élévation du soleil entrent dans les snapshots (les horaires de
  lever et coucher trahiraient la position du foyer).
- **Traitement** : une estimation alimente les États, alertes et conseils **comme une mesure**
  (décision d'Arnaud). L'UI la marque « estimée » et le texte des alertes dit « estimés » au lieu de
  « relevés ».

## Risques assumés

- `soleil_degc` n'est **pas calibré** : seulement 4 points de vérité. `scripts/validate_rooms.py`
  retire un thermostat à la fois et compare l'estimation à sa mesure réelle, pour garder le terme
  d'orientation seulement s'il bat la simple distance (`soleil_degc: 0` le désactive).
- Une estimation fausse peut déclencher une fausse alerte. Le critère S1 du PoC (≥ 90 % de
  Sollicitations pertinentes, ADR 0010) en pâtirait : à surveiller dans le Journal, et à repasser en
  « conseils seulement » si les alertes estimées sont mal notées.
