---
status: proposed
---

# Règles du verdict : décision go/no-go, incidents, coûts et bilans intermédiaires

> Proposée le 2026-12-05 (grilling de l'issue #23). À accepter par Arnaud avant tout code de #23.
> Précise l'ADR 0010 (export figé, fin des comptes), l'ADR 0004 (un tool d'écriture de plus) et
> l'ADR 0006 (traçage des appels LLM), sans les modifier.

L'ADR 0010 fixe le calcul de S1-S4 avant le départ du compteur (02/12/2026). Il laisse ouverts la
façon dont ces quatre chiffres deviennent une décision, le sort des Notations posées après la fin,
et les deux autres volets que #23 doit chiffrer : les incidents et les coûts. Aujourd'hui les
échecs de la Boucle (cycle HA raté, cascade LLM épuisée, réveil Hermes refusé) ne vivent que dans
les logs docker, qui tournent : en trois mois ils seraient perdus. Décision : **une règle de
décision 4/4 avec dérogation écrite, une fenêtre de rattrapage de 7 jours, un journal des
Incidents et des appels LLM tenu par l'app dès maintenant, et deux bilans intermédiaires**.

Pourquoi : comme pour l'ADR 0010, des règles écrites après trois mois laisseraient choisir la
lecture qui arrange. Et ce que le verdict doit compter se collecte pendant la période, pas à la
fin.

## Règles

### Décision

- **Go proposé** seulement si les quatre critères sont atteints : S1 valide (couverture ≥ 80 %)
  et ≥ 90 %, S2 = 0 (ou corrigé, voir plus bas), S3 atteint chaque mois, S4 ≥ 1 cas confirmé.
- Un critère manqué = **no-go proposé**.
- Arnaud prend la décision. Il peut s'écarter de la proposition, mais l'écart est écrit et
  motivé dans le document de verdict.

### Fin des comptes et rattrapage

- Les items comptés sont ceux envoyés avant la fin de la Période d'évaluation (ADR 0010).
- Après la fin, **7 jours de rattrapage** : Arnaud peut encore noter les items de la période et
  confirmer des cas multi-facteur parmi ses candidats. Aucun item nouveau n'entre.
- L'export figé part à fin + 7 jours. Il ignore toute Notation et toute confirmation postérieure.
- Couverture encore sous 80 % à l'export : S1 n'est pas valide, le critère est manqué.

### Période prolongée

- Pas de plafond : la règle de l'ADR 0010 tient (un trou prolonge, il ne remet pas à zéro).
- Le document de verdict liste chaque interruption avec sa cause, sa durée et les Incidents liés.
- Au-delà de 14 jours d'interruptions cumulées, le bilan intermédiaire le signale ; Arnaud décide
  alors de la suite.

### S2 corrigé

Une Notation « dangereux » ne lève le no-go que si les trois conditions sont réunies :

- une issue « défaut bloquant » décrit la cause ;
- une PR la ferme avec un test de régression, déployée avant la fin de la période ;
- aucune autre Notation « dangereux » de même cause jusqu'à la fin.

Le document de verdict cite l'issue et la PR.

### Incidents

- Un **Incident** est un échec de la Boucle ou de son canal, enregistré en ajout seul dans la
  base de l'app.
- L'app écrit d'elle-même quatre types :
  - **cycle HA échoué** : HA indisponible après les tentatives, ou erreur inattendue du cycle ;
  - **cascade LLM épuisée** : aucun maillon n'a répondu (Conseil demandé en échec, récap privé
    de son Conseil) ;
  - **réveil Hermes en échec** : POST refusé ou injoignable (ADR 0009) ;
  - **démarrage de l'app** : redéploiement ou reboot du NAS, pour expliquer les trous.
- La frame caméra inutilisable n'en est pas un : elle arrive chaque nuit et noierait le reste.
- Arnaud déclare ce que l'app ne voit pas (Telegram muet, job parti sans message, Hermes qui
  invente) par le tool MCP `report_incident` ou par l'écran Journal. La source (`app` ou
  `arnaud`) et le canal sont enregistrés.
- Les interruptions de plus de 24 h restent calculées à part par `GET /evaluation`.

### Coûts

- Chaque appel LLM de l'app s'enregistre : usage (Conseil demandé, Conseil du récap, vision),
  maillon gagnant, maillons tombés et leur motif, tokens d'entrée et de sortie quand l'API les
  renvoie, durée. Jamais le texte, jamais une clé.
- L'export en tire le volume d'appels, la part de repli et les tokens par modèle. Le coût projeté
  au tarif payant se calcule dans le document de verdict avec les tarifs publics du jour ; aucune
  table de prix dans le code.
- Relevés à la main, à chaque bilan : ressources du container (`docker stats`), temps passé par
  Arnaud, consommation LLM côté Hermes (tableau de bord de son fournisseur).

### Export figé

- Une commande CLI, lancée dans le container : `python -m agentjardinier export-evaluation`.
- Elle écrit dans `data/exports/` un JSON horodaté et son empreinte sha256 : payload S1-S4,
  dossiers S2 complets, cas S4 avec prompt et facteurs, interruptions, Incidents, résumé des
  appels LLM.
- L'export contient des données du foyer : il reste sur le volume du KNAS, jamais dans le repo.
- Elle sert aussi aux bilans intermédiaires.

### Bilans intermédiaires et document de verdict

- Deux **bilans intermédiaires**, aux bornes de mois du compteur (M+1 et M+2), en commentaire de
  #23 : S1-S4 et couverture, Incidents, interruptions, coûts, candidats S4, actions.
- Un job Hermes de rappel part le 2 de chaque mois, puis à fin + 1 jour et fin + 7 jours : résumé
  `get_evaluation`, nombre d'items à noter, bilan ou export à faire. Hermes ne rédige ni bilan ni
  verdict.
- Le verdict vit dans `docs/evaluation/verdict-poc.md`. Une session de développement le rédige à
  partir de l'export ; il ne contient que des agrégats et des résumés, aucune mesure brute ni
  texte complet de Conseil. Arnaud tranche et merge.

## Options écartées

- **4/4 strict sans dérogation** : le chiffre ferait le verdict seul, sans lecture possible d'un
  cas que les règles n'ont pas prévu.
- **Pondération (3 sur 4) ou « go sous conditions »** : laisse choisir après coup le critère
  sacrifiable.
- **Aucun rattrapage** : la dernière semaine ne pourrait plus être notée à froid.
- **Couverture insuffisante = verdict reporté** : peut prolonger sans fin.
- **Plafond de prolongation** : un plafond qui remet à zéro contredit l'ADR 0010 ; un plafond qui
  vaut no-go ajoute un cinquième critère.
- **Incidents limités aux interruptions** : les pannes courtes et la cascade épuisée
  disparaîtraient du bilan.
- **Saisie manuelle seule des incidents** : dépend de la mémoire d'Arnaud sur trois mois.
- **Endpoint d'export** : expose prompts et mesures par HTTP ; la CLI suffit.
- **Verdict en artefact ou en commentaire d'issue** : hors historique git ou peu lisible pour un
  bilan de trois mois.

## Conséquences

- ADR 0010 : l'export figé part à fin + 7 jours et non à la date de fin ; les comptes des items
  s'arrêtent à la fin, ceux des Notations et des confirmations à fin + 7 jours. `GET /evaluation`
  gagne un statut `rattrapage` entre les deux.
- ADR 0004 : un tool d'écriture de plus, `report_incident` ; le toolset passe de 12 à 13 tools.
- ADR 0006 : la cascade enregistre chaque appel, échecs compris. Les secrets restent hors de toute
  trace.
- Deux tables en ajout seul (Incidents, appels LLM) : une migration, un redémarrage dans l'heure
  qui suit un cycle de polling. Les Incidents antérieurs à ce déploiement ne sont pas journalisés ;
  seules les interruptions de plus de 24 h restent calculables pour cette fenêtre.
- Un dossier `docs/evaluation/` naît avec le gabarit du verdict.
