---
status: proposed
---

# Hermes enrichit la mémoire sourcée : réveil par webhook, sources vérifiées, relecture a posteriori

> Proposée le 2026-11-30 (grilling de l'issue #65), à accepter par Arnaud à la relecture de la PR.
> Amende partiellement l'ADR 0004 (sens du canal) et l'ADR 0008 (refus, sources, calendrier),
> sans les modifier.

L'ADR 0008 fait de la connaissance par espèce la mémoire sourcée de l'agent et laisse à #65 la
façon dont Hermes la complète pour une espèce inconnue. Une plante dont l'espèce n'a pas de Fiche
espèce est enregistrée comme Ébauche : seuils de la pièce, pas de rythme d'arrosage, pas de
guidance saisonnière, aucun conseil propre à l'espèce. Décision : **l'app réveille Hermes** dès
qu'une Ébauche apparaît ; Hermes rédige la fiche par recherche web, l'app **vérifie les sources**
avant de l'enregistrer, la fiche fait foi aussitôt et Arnaud la **relit après coup**, avec un droit
de refus qui ramène la version précédente.

Pourquoi : le principe « agent expert » (PRD, principe n°2) veut qu'une plante ajoutée par photo
soit documentée sans geste d'Arnaud ni session de développement. Le MCP de l'ADR 0004 est en pull :
seul, il ferait attendre l'Ébauche jusqu'au prochain passage d'un job. La plateforme webhook
d'Hermes est déjà active sur le KNAS (précédent : réveil de l'exécuteur de panier Chronodrive), ce
qui rend le réveil immédiat sans nouveau pont de messagerie. Le risque d'une fiche rédigée par un
modèle (GLM 5.3 Flash côté Hermes) est borné par un contrôle mécanique des sources plutôt que par
une relecture préalable, qui reviendrait à un geste par espèce.

## Règles

- **Réveil** : à la création d'une Ébauche, à la correction de son espèce et après un refus,
  l'app envoie un POST signé (HMAC) à une route du webhook Hermes. La route déclenche le job
  Hermes « documenter les Ébauches », qui tourne aussi une fois par jour en filet. Le POST n'est
  qu'un réveil, idempotent : le job relit toujours les lacunes par MCP. Sans secret configuré, le
  réveil est coupé (log) et le filet suffit ; l'app démarre quand même.
- **Lacunes** : un tool MCP de lecture sert les espèces à documenter, la méthode de rédaction
  (`docs/knowledge/methode-fiche.md`, déployée avec l'app) et le schéma attendu. Une Ébauche dont
  le nom n'est pas un binôme (genre nu, nom commun) est servie « nom à préciser » : Hermes ne
  rédige rien et demande le nom latin à Arnaud. `rattacher()` ne devine toujours jamais.
- **Écriture** : un tool MCP d'écriture ajoute une révision, création ou révision d'une fiche
  existante. L'auteur `hermes` est fixé par le serveur. Hermes révise une fiche existante
  seulement sur demande d'Arnaud ou lors de la relance après un refus, jamais de sa propre
  initiative.
- **Sources** : une révision d'Hermes cite chaque source avec son URL, un extrait mot pour mot et
  sa date de consultation. À l'écriture, l'app ouvre chaque URL : introuvable (404, DNS) = refus ;
  page lue sans le nom latin, un synonyme ou l'extrait = refus ; page qui bloque les robots (403,
  anti-bot) = « non vérifiable ». Il faut **au moins deux domaines distincts et au moins deux
  sources vérifiées** ; une source non vérifiable ne compte pas parmi les vérifiées. L'amorce
  garde ses URL simples.
- **Relecture a posteriori** : la fiche fait foi dès l'écriture et l'Ébauche est levée à chaud.
  Hermes notifie Arnaud (résumé, sources, statut de vérification de chacune).
- **Refus** : depuis Hermes (tool MCP) ou depuis l'app (bouton sur la fiche), avec un motif. Le
  refus s'ajoute comme un enregistrement, auteur `arnaud` ; rien ne s'efface. La révision refusée
  cesse de faire foi : la précédente revient, ou l'Ébauche si c'était une création. Le tool des
  lacunes ressert l'espèce avec le motif et Hermes retente une fois ; après un second refus, plus
  de relance automatique.
- **Calendrier** : une fiche peut porter des fenêtres d'exception (rempotage, taille, bouturage,
  engrais) et des notes de guidance, sourcées. Elles priment sur `config/calendar.yaml`, qui garde
  saisons, défauts, fréquences par groupe et ses exceptions actuelles.
- **Pas de trace git** : la base fait foi. Les sessions de développement n'écrivent plus de fiche.

## Options écartées

- **Job planifié seul** : pas de nouveau sens de canal, mais une Ébauche attend jusqu'au passage
  du job ; gardé comme filet, pas comme déclencheur.
- **Relecture avant usage** : une Ébauche durerait jusqu'à la relecture d'Arnaud, un geste par
  espèce, contraire au principe « agent expert ».
- **Sources citées sans vérification par l'app** : n'attrape pas l'URL inventée de mémoire, la
  panne la plus probable d'un modèle.
- **Export git des fiches par Hermes** : trace et sauvegarde, mais exige `gh` authentifié dans
  Hermes et réintroduit les conflits que l'ADR 0008 a écartés.

## Conséquences

- ADR 0004 : l'app parle désormais à Hermes dans un cas borné (réveil, sans contenu de Conseil).
  Hermes garde l'horloge ; un Hermes arrêté suspend la rédaction, le filet quotidien la reprend.
- ADR 0008 : la mémoire gagne un enregistrement de refus en ajout seul, des sources avec extrait
  et des champs de calendrier optionnels ; « la dernière révision fait foi » devient « la dernière
  révision non refusée fait foi ».
- L'app sort sur le réseau à chaque écriture d'Hermes (lecture des sources) : les tests le
  simulent, aucun réseau en test.
- Un secret HMAC partagé s'ajoute au `.env` du host et à la configuration Hermes (geste d'Arnaud,
  jamais par la conversation).
- La sauvegarde du volume `data/` devient plus pressante : elle reste un sujet ops distinct.
- La règle d'enrichissement de `docs/knowledge/README.md` est réécrite selon ces règles.
