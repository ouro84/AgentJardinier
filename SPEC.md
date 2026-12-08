# SPEC.md — Vérité de l'intégration Home Assistant

Ce fichier est la vérité sur les entités, endpoints et unités **mesurés** de l'instance HA d'Arnaud.
La loi — mesurer d'abord (appel API réel), ne jamais inventer un `entity_id`, une unité ou un état —
vit dans `AGENTS.md` ; ce fichier porte le protocole d'enregistrement des découvertes. Une case de
la checklist se coche dans la PR qui livre la mesure.

## Accès (pattern, jamais de valeurs ici)

- `HA_BASE_URL` : URL de base de l'instance (forme LAN ou forme tailnet — valeurs dans le `.env` du
  host de déploiement, jamais dans le repo).
- `HA_TOKEN` : long-lived access token en variable d'environnement — les règles de secret vivent
  dans `AGENTS.md`.
- Authentification : header `Authorization: Bearer $HA_TOKEN`.
- **Lecture seule** (ADR 0005) : uniquement des GET. Aucun appel de service, aucune écriture d'état.
  Une seule exception, actée par l'ADR 0015 : le service `weather.get_forecasts` (lecture pure).

## Endpoints utilisés (contrat public de l'API REST HA)

| Endpoint | Usage |
|---|---|
| `GET /api/states` | Listing des entités (découverte) |
| `GET /api/states/{entity_id}` | État courant d'une entité + attributs |
| `GET /api/camera_proxy/{entity_id}` | Frame courante d'une caméra (image) |
| `POST /api/services/weather/get_forecasts?return_response` | Prévisions horaires de la météo (exception ADR 0015, lecture pure) |

WebSocket hors scope (ADR 0005). `mobile_app` (notifications) non utilisé : le canal produit est
Hermes (ADR 0004).

## Sources mesurées

Chaque Source (voir `CONTEXT.md`) a sa ligne une fois mesurée. Statut initial : **à mesurer (M0)**.

### Climat Airzone (humidité et température par pièce)

Mesuré le 2026-11-17. Quatre zones, structures identiques.

| Pièce | `entity_id` | Attributs utilisés | Unités | Fixture |
|---|---|---|---|---|
| Salon | `climate.salon` | `current_temperature`, `current_humidity`, `hvac_action` | °C, % (implicites) | `tests/fixtures/airzone_climate.json` |
| Ch. Parents | `climate.ch_parents` | `current_temperature`, `current_humidity`, `hvac_action` | °C, % (implicites) | `tests/fixtures/airzone_climate.json` |
| Ch. Bastien | `climate.ch_bastien` | `current_temperature`, `current_humidity`, `hvac_action` | °C, % (implicites) | `tests/fixtures/airzone_climate.json` |
| Bureau | `climate.bureau` | `current_temperature`, `current_humidity`, `hvac_action` | °C, % (implicites) | `tests/fixtures/airzone_climate.json` |

- Aucun attribut d'unité n'est exposé sur les entités climate : unité implicite (°C pour les
  températures, % pour l'humidité), cohérente avec `min_temp` 15,0 / `max_temp` 30,0 et
  `target_temp_step` 0,5.
- Modes mesurés : `off, fan_only, cool, heat, dry` ; `hvac_action` présent (`idle`, `heating`…).
- L'API REST n'expose pas l'intégration source d'une entité (aucun marqueur « airzone » dans le
  listing des états) : zones confirmées Airzone par Arnaud (issue #1).
- Fixture : un objet d'état par zone (structure et `entity_id` réels, valeurs remplacées).

### Météo

Mesuré le 2026-11-17. Une seule entité `weather.*` sur l'instance.

| `entity_id` | Attributs utilisés | Unités | Fixture |
|---|---|---|---|
| `weather.forecast_maison` | `temperature`, `humidity`, `pressure`, `wind_speed`, `wind_bearing`, `dew_point`, `uv_index`, `cloud_coverage` | °C, %, hPa, km/h, mm | `tests/fixtures/weather_forecast_maison.json` |

- Attribution mesurée : **met.no** (« Weather forecast from met.no, delivered by the Norwegian
  Meteorological Institute »). Fournisseur acté : **statu quo met.no** (issue #30, 2026-11-17) —
  institut météorologique national norvégien, API publique sans clé ; pour la France, modèle
  global ECMWF rafraîchi toutes les 6 h (l'intégration HA rafraîchit l'entité toutes les
  55-65 min). Une bascule (Météo-France / meteo.ciel / Windy) reste possible au prix d'une
  re-mesure selon le protocole ci-dessus.
- **Prévisions** : la clé `forecast` n'existe plus dans les attributs d'état ; elle ne s'obtient que
  par le service `weather.get_forecasts`, appel de service autorisé **seul** par l'ADR 0015
  (exception à l'ADR 0005), voir « Prévisions horaires » ci-dessous.
- `state` = condition (`cloudy`, `rainy`, `sunny`…) ; `visibility_unit` (`km`) présent sans valeur
  de visibilité mesurée.

### Prévisions horaires (`weather.get_forecasts`)

Mesuré le 2026-12-08 sur `weather.forecast_maison` (`supported_features: 3` = prévisions
quotidiennes + horaires). `POST /api/services/weather/get_forecasts?return_response`, corps
`{"entity_id": "weather.forecast_maison", "type": "hourly"}`, 200.

| Champ de la réponse | Contenu | Unités |
|---|---|---|
| `service_response["weather.forecast_maison"]["forecast"]` | liste de **48** entrées horaires (de l'heure courante à +47 h) | |
| `datetime` | début de l'heure, ISO 8601 avec décalage (`+00:00`) | |
| `condition` | `cloudy`, `partlycloudy`, `rainy` observés ; les conditions d'orage et de grêle du vocabulaire HA (`hail`, `lightning`, `lightning-rainy`) n'ont pas été vues et restent à confirmer en conditions réelles | |
| `temperature` | température prévue | °C |
| `wind_speed`, `wind_bearing` | vent prévu | km/h, ° |
| `precipitation` | cumul de l'heure | mm |
| `humidity`, `cloud_coverage`, `uv_index` | autres champs, non utilisés | %, %, |

- Racine de la réponse : `changed_states` (vide, rien n'est modifié dans HA) et `service_response`.
- Le type `daily` répond aussi (6 jours, `templow` en plus) : non utilisé, `hourly` couvre les 48 h
  de l'horizon gel (ADR 0014).
- La réponse brute n'entre jamais dans les snapshots : seul un résumé (minimum de température sur
  48 h, vent maximum, cumul de pluie et première condition d'orage/grêle sur 24 h) est conservé,
  sous l'entité fictive `previsions.meteo` (`agentjardinier.forecast`).
- Fixture : `tests/fixtures/weather_get_forecasts_hourly.json` (réponse réelle, météo d'une
  localité non identifiable, aucune donnée personnelle).

### Caméras Netatmo

Mesuré le 2026-11-17. Deux caméras Netatmo ; `GET /api/camera_proxy/{entity_id}` testé.

| `entity_id` | Emplacement | Test `camera_proxy` | Fixture |
|---|---|---|---|
| `camera.camera_exterieure` | Extérieure (type Presence — attribut `light_state`) | 200, `image/jpeg` ✔ | `tests/fixtures/netatmo_camera.json` |
| `camera.kamera_salon` | Intérieure — **Source image M4** | 200, `image/jpeg` ✔ | `tests/fixtures/netatmo_camera.json` (`idle`), `tests/fixtures/netatmo_kamera_salon_streaming.json` (`streaming`) |

- **Re-mesure de `camera.kamera_salon` le 2026-11-29 (M4)** : état `streaming`, `monitoring: true`,
  attribut `motion_detection` présent (absent le 2026-11-17, quand l'état était `idle` avec
  `monitoring: false`) — la présence de la clé suit l'état de surveillance, elle n'est pas propre
  à la caméra extérieure. `light_state` existe aussi sur la caméra salon (valeur `null`).
  `camera_proxy` : 200, `image/jpeg`, **1280×720**, ~114 Ko ; 0,9 s puis 0,4 s (deux appels
  successifs renvoient les mêmes octets : frame en cache). Comportement de `camera_proxy` quand
  `monitoring: false` : **non mesuré** — le client #20 le traite comme une indisponibilité
  possible (mode dégradé), à constater en service.
- **Aucun indicateur de vision nocturne infrarouge** dans les attributs (ni `light_state`, ni
  `monitoring`) : le mode IR se détecte sur la frame elle-même (R≈G≈B → saturation nulle).
  Mesure de jour sur la zone des plantes (2026-11-29, frame couleur) : saturation moyenne ~62
  et luminance moyenne ~106 (échelle 0-255). **Mesure de nuit (2026-11-29, Relevés lumière réels
  de 18:55 à 21:44 UTC)** : saturation **0,0** sur la zone à chaque frame IR (le seuil de 8 tient
  avec une large marge, les frames couleur du jour allant de 65 à 136) ; luminance ~85-90, car la
  caméra compense l'obscurité en IR : la luminance n'a de sens qu'en lumière visible.
- `camera.kamera_garage` (état `unavailable`, sans marque Netatmo) : hors Source, pas de fixture.
- Premier appel `camera_proxy` : fetch côté cloud Netatmo — peut dépasser 45 s avant de répondre ;
  le client M1 prévoira un timeout généreux et une tolérance au premier échec.
- Attributs porteurs de données personnelles (`access_token`, `vpn_url`, `local_url`, `id`) :
  remplacés par des valeurs synthétiques dans la fixture ; structure et clés conservées
  (`motion_detection` n'existe que sur la caméra extérieure — présence de clé fidèle à la mesure).
- Frame de fixture : **synthétique** (`tests/fixtures/netatmo_camera_frame.jpg`), aucune vraie photo
  du foyer (issue #3).

#### Zone des plantes (ROI) de `camera.kamera_salon`

Mesuré le 2026-11-29 sur une frame réelle, lue une fois puis supprimée (jamais versionnée). Les
plantes du salon sont regroupées sur ~1 m², au fond à gauche du champ, partiellement masquées par
le mobilier du premier plan ; la zone retenue cadre la Plante ZZ, en excluant la porte-fenêtre en
contre-jour à sa droite. Validé par Arnaud (grilling M4).

| Repère | x | y | w | h |
|---|---|---|---|---|
| Fractions de l'image | 0,301 | 0,431 | 0,043 | 0,139 |
| Pixels sur 1280×720 | 385 | 310 | 55 | 100 |

- Fractions = référence (survivent à un changement de résolution) ; pixels donnés pour lecture.
- La caméra règle son exposition sur tout le champ : la luminance de la zone est **relative**
  (comparaison d'heure à heure, de jour à jour), pas un niveau de lumière absolu.
- Frames de fixture **synthétiques**, générées par `scripts/make_synthetic_frames.py` à la
  résolution et à la ROI mesurées : `tests/fixtures/kamera_salon_frame_color.jpg` (jour, couleur)
  et `tests/fixtures/kamera_salon_frame_ir.jpg` (nuit IR, R = G = B, encodée en JPEG couleur
  comme la sortie réelle).
- Une réorientation de la caméra invalide la ROI : re-mesurer selon ce protocole.

### Soleil (entité auxiliaire du Relevé lumière, pas une Source)

Mesuré le 2026-11-29. Une entité `sun.sun` (intégration Sun de HA, calcul local depuis la
position de l'instance).

| `entity_id` | États | Attributs utilisés | Unités | Fixture |
|---|---|---|---|---|
| `sun.sun` | `above_horizon`, `below_horizon` | `state` (jour/nuit), `elevation` | degrés | `tests/fixtures/sun.json` |

- Autres attributs présents : `azimuth`, `rising` (booléen), `next_dawn`, `next_dusk`,
  `next_midnight`, `next_noon`, `next_rising`, `next_setting` (horodatages ISO 8601 UTC).
- Les horaires réels trahissent la position du foyer : la fixture porte des horaires et angles
  **synthétiques** (deux instantanés, jour et nuit), structure et clés réelles.
- Usage M4 : distinguer lumière naturelle (soleil levé) et artificielle (soleil couché) dans le
  Relevé lumière.
- Usage ADR 0013 : `azimuth` et `elevation` seuls sont enregistrés dans les snapshots (terme
  d'ensoleillement des pièces estimées) ; les horaires `next_*` n'y entrent jamais.

### Volets (mesurés, non utilisés)

Mesuré le 2026-11-29. Neuf entités `cover.*`, dont trois au salon : `cover.volet_salon_arriere`,
`cover.volet_salon_piscine`, `cover.volet_salon_terrasse` ; les six autres couvrent cellier,
cuisine et chambres (sans intérêt pour la Boucle, non listés).

- États `open` / `closed` ; attributs `current_position`, `is_closed`, `device_class`, `target`,
  `remote_address`, `supported_features` (plus `cmd_*` et `last_cmd` sur certains volets).
- **Position jugée non fiable par Arnaud (2026-11-29)** : hors Source, pas de fixture. Une
  réutilisation (estimer la lumière naturelle entrante) exigera une re-mesure de fiabilité.

## Checklist M0 — découverte

- [x] Lister les entités climat Airzone et enregistrer pièce → `entity_id` + unités réelles.
- [x] Mesurer l'entité météo MET et ses attributs utiles (temp, humidité, prévisions ?).
- [x] Lister les entités caméra Netatmo et vérifier que `GET /api/camera_proxy/{id}` renvoie une image.
- [x] Enregistrer une fixture anonymisée par Source dans `tests/fixtures/`.

## Checklist M6 — plantes d'extérieur (mesure)

- [x] Mesurer `weather.get_forecasts` (type `hourly`) et enregistrer sa fixture (2026-12-08).
- [ ] Constater une condition d'orage ou de grêle réelle dans les prévisions (`hail`, `lightning`,
  `lightning-rainy`) — à l'occasion d'un épisode orageux.

## Checklist M4 — Source image (mesure)

- [x] Re-mesurer `camera.kamera_salon` (état, attributs, résolution et poids de la frame).
- [x] Établir l'absence d'indicateur IR dans les attributs (détection sur la frame).
- [x] Mesurer et valider la zone des plantes (ROI) sur une frame réelle non conservée.
- [x] Mesurer `sun.sun` et enregistrer sa fixture synthétique.
- [x] Mesurer les volets (`cover.*`) et acter leur non-usage.
- [x] Générer les frames synthétiques jour/IR à la résolution et à la ROI mesurées.
- [x] Mesurer saturation et luminance de la zone sur une frame IR réelle (nuit) — 2026-11-29 : saturation 0,0, luminance sans signification en IR.
- [ ] Constater le comportement de `camera_proxy` quand `monitoring: false` — pendant #20.

## Protocole de fixtures

- Structure et `entity_id` **réels** (c'est ce qu'on teste), valeurs **représentatives et non
  personnelles** : les valeurs brutes traceraient la vie du foyer (présence, habitudes). On garde
  unités et précision, on remplace les mesures par des valeurs plausibles.
- Une découverte nouvelle = une fixture nouvelle. Réparer une casse API = mettre à jour la fixture
  qui montre la casse.

## Contexte de l'instance (mesuré, stable)

- HA Container (sans Supervisor → pas d'add-ons) sur le KNAS, port 8123.
- 148 entités (mesuré 2026-11-17), unités métriques, fuseau Europe/Paris.
- 3 automations côté HA (mesuré 2026-11-17 ; la lecture seule du projet n'en dépend pas), pas de
  scene ni de script.
