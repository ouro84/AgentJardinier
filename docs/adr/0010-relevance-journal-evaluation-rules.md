---
status: accepted
---

# Journal de pertinence : ce qui se note, par quel canal, et comment se calculent S1-S4

> Acceptée par Arnaud le 2026-11-30 (grilling de l'issue #22, PR #88).
> Amendée le 2026-11-30, amendement accepté par Arnaud le 2026-12-02 (PR #90) : familles lumière,
> saison et météo, revues à l'implémentation du prompt enrichi.
> Précise l'ADR 0002 (entrées du Conseil) et l'ADR 0004 (un tool d'écriture de plus), sans les
> modifier.

Le verdict du PoC (PRD § 3, #23) se prend sur quatre critères mesurés pendant **3 mois de service
continu** : S1 (≥ 90 % de Sollicitations pertinentes), S2 (0 Conseil dangereux), S3 (≥ 1 Conseil
proactif et actionnable par mois) et S4 (≥ 1 cas multi-facteur documenté). En M3, la notation
existe en partie : pertinent oui/non sur les Sollicitations poussées, depuis l'écran Journal
seulement. Il manque le niveau « dangereux », les Conseils demandés, la notation à chaud depuis
Hermes, la preuve du multi-facteur et des règles de calcul fixées avant de compter. Décision :
**une Notation à trois niveaux sur deux familles d'items, par l'UI et par Hermes, et des règles de
calcul figées ici**, pour que le verdict ne puisse pas les réinterpréter après coup.

Pourquoi : S1-S4 jugent le produit, pas le code. Des règles écrites après trois mois de données
laisseraient choisir la lecture qui arrange. Les fixer avant le départ du compteur rend le verdict
falsifiable.

## Règles

### Ce qui se note

- **Items notables** : chaque Sollicitation poussée (`sollicitations_log` : alerte d'État, retard
  d'entretien, consigne météo, guidance, récap) et chaque Conseil demandé par Arnaud
  (`advice_log` d'origine `demande`). Une Notation par item.
- Le Conseil que le récap embarque (`advice_log` d'origine `recap`) se note **avec le récap**,
  jamais à part : pas de double compte.
- Le dialogue libre d'Hermes (réponses rédigées par Hermes à partir de `get_states`,
  `get_history`…) reste hors journal : l'app n'en garde aucune trace et le texte serait celui
  d'Hermes, pas celui de l'agent.

### La Notation

- Trois niveaux : **pertinent**, **non pertinent**, **dangereux**. Dangereux exige un motif court ;
  il compte comme non pertinent pour S1.
- Ajout seul : re-noter un item ajoute une Notation, la plus récente fait foi. Rien ne s'efface.
- Une Notation « dangereux » ne bloque rien en direct (aucun couplage entre notation et Boucle).
  Le Journal la met en tête ; elle devient une issue « défaut bloquant », ouverte à la session de
  développement suivante.

### Le canal (P9)

- **UI** : l'écran Journal (E7) note tous les items, sert au rattrapage et à la relecture.
- **Hermes** : chaque texte servi à Hermes (`get_pending_alerts`, `get_recap`, `get_advice`) se
  termine par une référence courte, `réf. S<id>` pour une Sollicitation, `réf. C<id>` pour un
  Conseil. Arnaud répond au message (« pas pertinent », « dangereux : motif ») ; Hermes lit la
  référence et appelle le tool MCP `rate`. Sans référence lisible, Hermes demande ; il ne devine
  jamais l'item. Le canal (`ui` ou `hermes`) est enregistré avec la Notation.

### S1 — pertinence

- S1 = items notés pertinents / items notés, sur la Période d'évaluation.
- La **couverture** (items notés / items servis) s'affiche à côté. S1 n'est valide pour le
  verdict qu'avec une couverture **≥ 80 %**. En dessous, le Journal signale les items « à noter »
  et le récap du dimanche en rappelle le nombre.

### S2 — danger

- S2 = nombre d'items dont la Notation en vigueur est « dangereux ».
- S2 > 0 vaut no-go, sauf correction documentée dans le dossier S2 (cause, correctif, preuve
  qu'il ne se reproduit plus).

### S3 — proactivité

- Toute Sollicitation poussée est proactive par nature.
- **Actionnable** se déduit à l'envoi, par type, et s'enregistre avec la Sollicitation : retard,
  guidance, alerte d'État et consigne météo le sont ; le récap l'est seulement s'il porte son
  Conseil (le récap trace déjà quand la cascade LLM l'en a privé).
- Compte pour S3 : une Sollicitation poussée, actionnable et notée pertinente. Seuil : au moins
  une par mois de Période d'évaluation.

### S4 — cas multi-facteur

- Chaque Conseil enregistre le **prompt** envoyé au LLM et une liste structurée de **facteurs**
  par plante, rangés en cinq familles :
  - **climat** : un État de pièce hors zone ;
  - **entretien** : un retard calculé par l'app (dernière Déclaration face à la fréquence
    saisonnière) ;
  - **lumière** : pour les plantes de la pièce de la caméra, sur les 7 derniers jours, la part
    de Relevés « naturelle » parmi les Relevés pris soleil levé passe sous un seuil déclaré en
    data (`config/thresholds.yaml`, `lumiere.part_jour_eclairee_min`, 0,5 par défaut, à caler
    sur les Relevés de #20). Moins de 12 Relevés soleil levé sur la fenêtre : la famille reste
    inactive, faute de données ;
  - **saison** : une fenêtre de calendrier ouverte pour la plante ce mois-ci (rempotage, taille,
    bouturage, engrais, note de guidance de l'espèce). Une fenêtre ouverte les 12 mois ne compte
    pas : elle ne dit rien de la saison et ferait de la plante un candidat permanent ;
  - **météo** : la température relevée passe sous le seuil de gel ou au-dessus du seuil de
    canicule. Ce sont les seuils de la consigne météo (M2b), sortis du code vers la data
    (`config/thresholds.yaml`, `meteo.gel` et `meteo.canicule`, 0 °C et 32 °C par défaut) :
    une seule définition sert la consigne et le facteur. Ce n'est pas un État : les États de
    pièce ne dépendent toujours pas de la météo.
- Une famille ne compte que si elle est présente dans le prompt : le prompt du Conseil reçoit
  donc le résumé lumière sur 7 jours, le retard calculé et la fenêtre de saison (ADR 0002 : les
  règles calculent, le LLM formule). Cet enrichissement est déployé avant le départ du compteur.
- Pourquoi une fenêtre de 7 jours pour la lumière : le récap part le dimanche à 19h, soleil
  couché une bonne partie de l'année. Le dernier Relevé serait presque toujours « artificielle »
  et ferait de chaque plante du salon un faux candidat. Compter parmi les seuls Relevés soleil
  levé rend la règle indépendante de la durée du jour.
- **Candidat** : un Conseil dont au moins une plante cumule au moins deux familles actives.
- **Cas multi-facteur** : un candidat confirmé par Arnaud dans le Journal avec une phrase qui dit
  pourquoi une règle Home Assistant ne l'aurait pas produit. S4 est atteint avec un cas.

### Période d'évaluation et service continu

- Le compteur part au premier déploiement qui contient le journal M5 et le prompt enrichi, après
  la fin de l'observation #20. La date de départ vit en configuration, jamais dans le code.
- **Service continu** : aucun trou de polling de plus de 24 h et au moins un appel d'un job Hermes
  par jour. Les appels des jobs sont journalisés pour le prouver.
- Un trou ne remet pas le compteur à zéro : il prolonge la Période d'évaluation de sa durée.
- Les stats se calculent sur la Période d'évaluation, globalement et par mois de compteur. Les
  items antérieurs au départ restent dans le journal, hors calcul.

### Où vivent les stats

- Un module pur calcule S1-S4, la couverture et la continuité ; il se teste sur fixtures.
- Il est servi par `GET /evaluation`, affiché en tête du Journal et lu par le tool MCP
  `get_evaluation`.
- Le verdict #23 cite un export figé à la date de fin : stats, dossiers S2 et cas S4.

## Options écartées

- **Notation oui/non avec drapeau danger indépendant** : un Conseil pourrait être pertinent et
  dangereux à la fois, moins lisible pour le verdict.
- **Blocage automatique sur « dangereux »** : couple la notation à la Boucle et peut couper la
  proactivité (S3) sur une erreur de saisie.
- **Notation Telegram sans référence** (résolution par plante, type et date) : ambiguë dès que
  deux Sollicitations proches visent la même plante.
- **« Actionnable » déclaré par Arnaud** : un second geste par Notation, sur chaque canal.
- **Non noté = non pertinent** : chaque oubli ferait baisser S1 sans rien dire de l'agent.
- **Cas multi-facteur rédigé à la main dans #23** : le cas se perd en trois mois et rien ne prouve
  les entrées du Conseil.
- **Compteur au 30/11, rétroactif** : mélange deux versions du moteur et la période
  d'observation #20.

## Conséquences

- ADR 0002 : le prompt du Conseil reçoit trois entrées de plus (résumé lumière sur 7 jours,
  retard calculé, fenêtre de saison). Le LLM reste borné à la formulation.
- `config/thresholds.yaml` gagne deux sections optionnelles, `lumiere` et `meteo`, avec des
  défauts dans le code : la copie du host, hors tarball, n'a pas besoin d'être modifiée pour
  démarrer.
- ADR 0004 : deux tools de plus, `rate` (écriture d'une Notation) et `get_evaluation` (lecture) ;
  le toolset passe de 10 à 12 tools. Les textes relayés par Hermes portent une référence.
- La table `ratings` de M3 est reprise dans un journal de Notations plus large ; elle n'est plus
  écrite, rien ne s'efface.
- `advice_log` garde désormais le prompt et les facteurs de chaque Conseil : la base grossit, et
  elle contient des mesures du foyer. Elle reste sur le volume du KNAS, hors du repo.
- Le récap du dimanche gagne une ligne « à noter » tant que la couverture est sous 80 %.
- Aucun redéploiement pendant l'observation #20 : le journal M5 et le prompt enrichi partent
  ensemble, en un seul déploiement.
