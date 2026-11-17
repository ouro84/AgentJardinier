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

## Endpoints utilisés (contrat public de l'API REST HA)

| Endpoint | Usage |
|---|---|
| `GET /api/states` | Listing des entités (découverte) |
| `GET /api/states/{entity_id}` | État courant d'une entité + attributs |
| `GET /api/camera_proxy/{entity_id}` | Frame courante d'une caméra (image) |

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
- **Prévisions hors portée en lecture seule** : la clé `forecast` n'existe plus dans les attributs
  d'état ; la récupérer exige le service `weather.get_forecasts` (appel de service interdit par
  l'ADR 0005). Le mode dégradé ne disposera que des conditions courantes — limite valable quel que
  soit le fournisseur.
- `state` = condition (`cloudy`, `rainy`, `sunny`…) ; `visibility_unit` (`km`) présent sans valeur
  de visibilité mesurée.

### Caméras Netatmo

Mesuré le 2026-11-17. Deux caméras Netatmo ; `GET /api/camera_proxy/{entity_id}` testé.

| `entity_id` | Emplacement | Test `camera_proxy` | Fixture |
|---|---|---|---|
| `camera.camera_exterieure` | Extérieure (type Presence — attribut `light_state`) | 200, `image/jpeg` ✔ | `tests/fixtures/netatmo_camera.json` |
| `camera.kamera_salon` | Intérieure | 200, `image/jpeg` ✔ | `tests/fixtures/netatmo_camera.json` |

- `camera.kamera_garage` (état `unavailable`, sans marque Netatmo) : hors Source, pas de fixture.
- Premier appel `camera_proxy` : fetch côté cloud Netatmo — peut dépasser 45 s avant de répondre ;
  le client M1 prévoira un timeout généreux et une tolérance au premier échec.
- Attributs porteurs de données personnelles (`access_token`, `vpn_url`, `local_url`, `id`) :
  remplacés par des valeurs synthétiques dans la fixture ; structure et clés conservées
  (`motion_detection` n'existe que sur la caméra extérieure — présence de clé fidèle à la mesure).
- Frame de fixture : **synthétique** (`tests/fixtures/netatmo_camera_frame.jpg`), aucune vraie photo
  du foyer (issue #3).

## Checklist M0 — découverte

- [x] Lister les entités climat Airzone et enregistrer pièce → `entity_id` + unités réelles.
- [x] Mesurer l'entité météo MET et ses attributs utiles (temp, humidité, prévisions ?).
- [x] Lister les entités caméra Netatmo et vérifier que `GET /api/camera_proxy/{id}` renvoie une image.
- [x] Enregistrer une fixture anonymisée par Source dans `tests/fixtures/`.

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
