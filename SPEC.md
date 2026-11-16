# SPEC.md — Vérité de l'intégration Home Assistant

Ce fichier est la vérité sur les entités, endpoints et unités **mesurés** de l'instance HA d'Arnaud.
Règle absolue : on n'invente jamais un `entity_id`, une unité ou un état. On mesure d'abord (appel
API réel), puis on enregistre la découverte ici avec sa fixture. Une case de la checklist se coche
dans la PR qui livre la mesure.

## Accès (pattern, jamais de valeurs ici)

- `HA_BASE_URL` : URL de base de l'instance (forme LAN ou forme tailnet — valeurs dans le `.env` du
  host de déploiement, jamais dans le repo).
- `HA_TOKEN` : long-lived access token, en variable d'environnement. Jamais en dur, jamais en log,
  jamais en test. Le code doit échouer avec un message clair s'il est absent.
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

| Pièce | `entity_id` | Attributs utilisés | Unités | Fixture |
|---|---|---|---|---|
| à mesurer | à mesurer | `current_temperature`, `current_humidity` | à mesurer | à enregistrer |

### Météo (intégration MET France)

| `entity_id` | Attributs utilisés | Unités | Fixture |
|---|---|---|---|
| à mesurer | température, humidité, prévisions éventuelles | à mesurer | à enregistrer |

### Caméras Netatmo

| `entity_id` | Emplacement | Test `camera_proxy` | Fixture |
|---|---|---|---|
| à mesurer | à mesurer | à vérifier (image reçue ?) | à enregistrer |

## Checklist M0 — découverte

- [ ] Lister les entités climat Airzone et enregistrer pièce → `entity_id` + unités réelles.
- [ ] Mesurer l'entité météo MET et ses attributs utiles (temp, humidité, prévisions ?).
- [ ] Lister les entités caméra Netatmo et vérifier que `GET /api/camera_proxy/{id}` renvoie une image.
- [ ] Enregistrer une fixture anonymisée par Source dans `tests/fixtures/`.

## Protocole de fixtures

- Structure et `entity_id` **réels** (c'est ce qu'on teste), valeurs **représentatives et non
  personnelles** : les valeurs brutes traceraient la vie du foyer (présence, habitudes). On garde
  unités et précision, on remplace les mesures par des valeurs plausibles.
- Une découverte nouvelle = une fixture nouvelle. Réparer une casse API = mettre à jour la fixture
  qui montre la casse.

## Contexte de l'instance (mesuré, stable)

- HA Container (sans Supervisor → pas d'add-ons) sur le KNAS, port 8123.
- ~213 entités, unités métriques, fuseau Europe/Paris.
- Aucune automatisation/scene/script côté HA aujourd'hui.
