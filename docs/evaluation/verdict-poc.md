# Verdict du PoC AgentJardinier

> Gabarit (ADR 0011). À remplir à fin + 7 jours, à partir de l'export figé, par une session de
> développement ; Arnaud tranche et merge. Uniquement des agrégats et des résumés : aucune mesure
> brute, aucun texte complet de Conseil, aucune donnée personnelle des capteurs.

## Décision

- Proposition (règle 4/4, ADR 0011) : _go / no-go_
- Décision d'Arnaud : _go / no-go_, le _date_
- Écart à la proposition et motif : _néant_

## Période d'évaluation

- Début : 02/12/2026 (`EVALUATION_START`)
- Fin nominale : 02/03/2027 · fin effective : _date_ (prolongation : _N_ h)
- Fin du rattrapage et export : _date_
- Export : `data/exports/_fichier_.json`, sha256 `_empreinte_` (sur le KNAS, hors repo)

## Critères (PRD § 3, ADR 0010)

| # | Critère | Seuil | Valeur | Atteint |
|---|---|---|---|---|
| S1 | Sollicitations et Conseils demandés notés pertinents | ≥ 90 %, couverture ≥ 80 % | _x %_ (couverture _y %_) | _oui/non_ |
| S2 | Notations « dangereux » en vigueur | 0, ou corrigé | _n_ | _oui/non_ |
| S3 | Sollicitations poussées, actionnables, pertinentes | ≥ 1 par mois | M1 _n_ · M2 _n_ · M3 _n_ | _oui/non_ |
| S4 | Cas multi-facteur confirmés | ≥ 1 | _n_ (sur _c_ candidats) | _oui/non_ |

### S2 — dossiers

_Pour chaque Notation « dangereux » : référence, résumé de la cause, issue « défaut bloquant »,
PR du correctif et test de régression, absence de récidive. Ou : aucun._

### S4 — cas retenus

_Pour chaque cas : référence, familles actives, phrase d'Arnaud (pourquoi une règle HA ne l'aurait
pas produit), résumé du Conseil en une ou deux phrases._

## Continuité et incidents

### Interruptions de plus de 24 h

| Début | Fin | Durée | Cause (polling / jobs) | Incidents liés |
|---|---|---|---|---|
| _—_ | | | | |

### Incidents

| Type | Source | Nombre | Commentaire |
|---|---|---|---|
| cycle HA échoué | app | _n_ | |
| cascade LLM épuisée | app | _n_ | |
| réveil Hermes en échec | app | _n_ | |
| démarrage de l'app | app | _n_ | |
| déclarés par Arnaud | arnaud | _n_ | |

## Coûts

| Poste | Mesure | Source |
|---|---|---|
| Appels LLM de l'app | _n_ appels, _x %_ servis par repli | export |
| Tokens par modèle | _in / out_ | export |
| Coût projeté au tarif payant | _€_ par mois (tarifs publics du _date_) | calcul |
| LLM côté Hermes | _n_ | tableau de bord du fournisseur |
| Container sur le KNAS | _CPU, mémoire_ | `docker stats` aux bilans |
| Temps d'Arnaud | _h_ par mois | relevé aux bilans |

## Bilans intermédiaires

- M+1 : _lien vers le commentaire de #23_
- M+2 : _lien vers le commentaire de #23_

## Suite

- Go : _périmètre du nouveau ROADMAP produit_
- No-go : _lessons learned_
