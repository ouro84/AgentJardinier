---
status: accepted
---

# Exception à l'ADR 0005 : l'appel de service `weather.get_forecasts`

> Acceptée par Arnaud le 2026-12-08 (grilling de l'issue #123). Amende l'ADR 0005 (HA en polling
> REST, lecture seule) pour un seul appel de service ; le reste de l'ADR 0005 est inchangé.

L'ADR 0005 interdit tout appel de service HA. Or la clé `forecast` a disparu des attributs de
`weather.forecast_maison` (SPEC § Météo) : les prévisions ne s'obtiennent que par le service
`weather.get_forecasts` (réponse via `POST /api/services/weather/get_forecasts?return_response`).
Sans elles, une alerte gel sur la température courante arrive trop tard pour rentrer une plante.
Décision : **autoriser cet appel, et lui seul** (exception explicite d'Arnaud, comme l'exige
l'ADR 0005).

## Règles

- L'exception couvre **uniquement** `weather.get_forecasts` sur l'entité `weather.forecast_maison`,
  avec `return_response`. Aucun autre service, aucune autre entité, aucune écriture d'état.
- C'est une lecture pure : le service renvoie les prévisions sans rien modifier dans HA. Le client
  HA l'expose par une méthode dédiée qui refuse tout autre service, de sorte qu'un second appel de
  service reste impossible sans modifier le code et cette ADR.
- Type de prévision : `hourly`, pour couvrir l'horizon de 48 h (ADR 0014). La réponse sert à
  calculer les États `gel_prevu`, `vent_fort` et `orage_grele` et la règle de pluie ; elle n'est
  jamais renvoyée telle quelle à l'extérieur.
- Un appel par cycle de polling, après la lecture de l'entité météo. S'il échoue, le cycle ne
  s'arrête pas : les États fondés sur les prévisions sont absents pour ce cycle (jamais devinés) et
  l'échec est journalisé comme celui d'une autre Source. Les États courants restent calculés.
- Seules les valeurs utiles entrent dans les snapshots (minimum de température et pluie sur
  l'horizon, vent maximum, présence d'une condition d'orage ou de grêle), pas la réponse brute.
- Une fixture de la réponse réelle est mesurée d'abord et enregistrée dans `SPEC.md` (protocole du
  projet : on n'invente ni un champ ni une unité). Fait le 2026-12-08 : 48 entrées horaires, jeton
  accepté, `changed_states` vide.
- Le résumé est stocké sous l'entité fictive `previsions.meteo`, dans le même écrit que les Sources
  du cycle (un seul `save_cycle`).

## Conséquences

- Un appel de service de plus à chaque cycle, pendant la Période d'évaluation (décision d'Arnaud,
  consignée dans l'ADR 0014). L'ajout est lisible dans le Journal des appels et les Incidents.
- Le jeton HA doit être autorisé à appeler ce service ; il l'est déjà s'il n'est pas restreint par
  entité. À vérifier lors de la mesure.
- Toute autre exception à l'ADR 0005 (publication des Conseils dans HA, par exemple) reste soumise
  à un accord explicite et à une nouvelle ADR.
