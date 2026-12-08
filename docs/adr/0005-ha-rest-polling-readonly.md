# HA en polling REST, lecture seule

Trois modes d'intégration étaient possibles : REST polling, WebSocket temps réel, ou écriture dans
HA (les add-ons sont de toute façon impossibles : HA tourne en Container sans Supervisor). Décision
(grilling du 2026-11-16) : **polling REST toutes les 15-60 minutes**, token long-lived en variable
d'environnement, en **lecture seule** — aucun appel de service, aucune écriture d'état. Les frames
caméra se lisent via `GET /api/camera_proxy/{entity_id}`, qui est un GET.

Pourquoi : rien dans une boucle plante ne demande le temps réel ; le WebSocket ajoute de la
complexité de connexion pour zéro gain ; l'écriture dans HA requiert l'accord explicite d'Arnaud
règle du projet. Le precedent client HA REST mocké respx est réutilisé.

## Conséquences

- La fraîcheur des données est bornée par l'intervalle de polling — suffisant pour du végétal.
- Publier un jour les Conseils dans HA (entité sensor « conseil du jour », dashboard) est un choix
  post-PoC qui exigera l'accord explicite d'Arnaud ; hors scope du PoC.
- Exception actée le 2026-12-08 : l'appel de service `weather.get_forecasts`, lecture pure des
  prévisions météo, est autorisé seul (ADR 0015, plantes d'extérieur).
