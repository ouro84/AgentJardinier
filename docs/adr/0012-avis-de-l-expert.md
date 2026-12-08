---
status: accepted
---

# L'Avis de l'expert : une réponse à une question avec photo, distincte du Conseil

> Acceptée par Arnaud le 2026-12-07 (grilling de l'issue #110).
> Précise l'ADR 0008 (le jugement du modèle, hors Conseil), l'ADR 0010 (items notables) et
> l'ADR 0011 (usages du Journal des appels), sans les modifier.
> Amendée le 2026-12-08 par Arnaud, après essai : la forme « trois blocs fixes » était trop lourde
> et répétée à chaque échange du fil ; les blocs deviennent conditionnels et seul le premier message
> d'un fil les porte (« Forme de l'Avis »).

Le PRD (P10, principe n°2) veut qu'Arnaud puisse poser une question à l'agent avec une photo de
l'état d'une plante, et que la réponse s'appuie sur la Fiche espèce, l'historique de la plante et la
photo. L'ADR 0008 interdit qu'un Conseil repose sur la mémoire du modèle : or lire une photo
(taches brunes, feuilles jaunes) est un jugement du modèle. Décision : la réponse à une question
est un **Avis de l'expert**, un type distinct du Conseil. Le jugement du modèle y est permis **à
condition d'être étiqueté et borné** ; la règle des Conseils ne change pas.

Pourquoi : une règle stricte (« seulement ce que dit la fiche ») viderait la photo de son intérêt,
et une règle ouverte exposerait S2 (zéro Conseil dangereux). Un type de réponse à part garde la
règle sourcée là où elle protège le plus, et rend le jugement du modèle visible et noté.

## Règles

### Forme de l'Avis

- Une **réponse directe** à la question ouvre l'Avis (une ou deux phrases), suivie de blocs
  titrés **conditionnels**, sans rien de superflu :
  1. « Ce que je vois » : seulement si une photo est jointe à cet échange ; les observations lues
     sur la photo, présentées comme des observations et non comme un diagnostic, chacune avec une
     certitude (**net**, **probable**, **incertain**) ;
  2. « Ce que dit la fiche » : seulement si un point de la Fiche espèce éclaire la question ; on
     cite ce point et sa source, jamais la fiche entière (Arnaud l'a sous les yeux à l'écran
     précédent) ;
  3. « Ce que je te propose » : seulement s'il y a un geste d'entretien nouveau.
- **Dans un fil**, seul le premier message a cette forme. Les suivants sont de la discussion :
  l'agent répond à la nouvelle question comme un assistant conversationnel, sans blocs titrés,
  sans répéter la fiche, les gestes ni les observations déjà donnés, en s'appuyant sur les
  échanges précédents. Quand Arnaud répond à une vérification que l'agent avait proposée (l'identité
  de la plante, par exemple), l'agent prend sa réponse pour acquise, ne redemande pas la même
  vérification et n'en répète pas l'alerte. Les garde-fous ci-dessous s'appliquent à chaque message.
- Ce qui vient du jugement du modèle porte la mention « avis du modèle, non sourcé » et reste
  séparé de ce qui vient de la fiche.
- Une Ébauche (espèce sans fiche) n'a aucune prescription : l'Avis dit que l'espèce n'est pas
  documentée et s'en tient à ce que montre la photo.
- Une photo qui ne ressemble pas à l'espèce de la fiche est signalée dans l'Avis ; il ne répond
  pas comme si c'était la bonne plante.

### Garde-fous

- **Aucun traitement chimique** (insecticide, fongicide, produit, dose) **ni geste irréversible**
  (taille sévère, rempotage d'urgence) tiré de la seule connaissance du modèle : l'Avis renvoie
  vers une vérification (pépiniériste, fiche à documenter par Hermes) au lieu de prescrire.
- **Certitude incertaine** ou hésitation entre deux diagnostics : l'Avis dit qu'il ne tranche pas
  et liste ce qui permettrait de trancher (autre photo, délai d'observation, avis d'un
  pépiniériste).
- **Cas grave** : un garde-fou déterministe précède tout appel au modèle. Une question qui touche
  à une ingestion, une toxicité, un animal ou un enfant reçoit un message fixe (centre antipoison,
  15 en cas d'urgence, vétérinaire pour un animal), sans modèle. L'échange est enregistré avec le
  statut `oriente`. Le garde-fou s'applique à chaque échange d'un fil et sur-déclenche
  volontairement : une fausse alerte coûte un message, un oubli coûte S2.

### Plante, fil et mémoire

- La plante est **choisie par Arnaud**, depuis sa fiche : jamais devinée par la photo ni par le
  nom dans la question.
- L'Avis relit la Fiche espèce et ses sources, les écarts de l'Inventaire, les États courants de la
  pièce, les Déclarations des 30 derniers jours et la dernière de chaque type, les Conseils passés,
  le résumé lumière sur 7 jours (pièce de la caméra) et les échanges du fil.
- Un **fil** court, côté serveur : une plante par fil, **5 échanges au plus**, chaque échange est
  un Avis noté séparément. Texte seul en base, en ajout seul (table `avis_expert`, sans colonne
  image). La photo n'est lue qu'à l'échange où elle est jointe, jamais conservée, jamais
  journalisée ; les échanges suivants ne voient d'elle que le texte déjà rédigé.

### Appels LLM, plafond et dégradation

- Deux appels : la **vision** extrait des observations structurées de la photo (signes visibles
  avec zone et certitude, espèce plausible), puis la **cascade texte** existante rédige l'Avis à
  partir de la fiche, de l'historique et de ces observations. Le prompt de la vision sépare un
  signe anormal d'un caractère normal de l'espèce (une panachure n'est pas une anomalie), mesuré
  le 2026-12-07 (#110, PR 1).
- Les usages `avis_vision` et `avis_texte` s'ajoutent au Journal des appels (ADR 0011), sans texte
  ni photo.
- **Plafond** : 10 Avis servis par un modèle sur 24 heures glissantes, pour que les quotas gratuits
  partagés ne privent pas le récap (S3). Au-delà, un message « reviens plus tard », sans appel LLM.
  Un échange `oriente` ne compte pas.
- **Vision indisponible** : l'Avis se rédige sur la question, la fiche et l'historique, avec la
  mention « je n'ai pas pu lire la photo » et sans bloc « Ce que je vois » ; un Incident « cascade
  LLM épuisée » est enregistré. La photo n'est pas gardée pour réessayer : Arnaud la renvoie.
  Cascade texte indisponible aussi : « expert indisponible », aucun Avis.

### Évaluation

- Les Avis se **notent** (même Notation à trois niveaux, même Journal, onglet « Avis ») mais
  restent **hors de S1, de la couverture de 80 % et de S2** pour la Période d'évaluation en cours
  (ADR 0010 intact). `GET /evaluation` et `get_evaluation` les affichent à part.
- Un Avis noté « dangereux » est listé dans un dossier d'information du verdict et ouvre une issue
  « défaut bloquant », sans effet sur S2.
- À l'échéance du 2027-03-02, Arnaud décide de les intégrer ou non à un prochain cycle
  d'évaluation ; cela relève d'un amendement de l'ADR 0010, pas de cette décision.

### Canal

- Le premier pas passe par l'app (écran sur la fiche plante). Mesuré dans le source de Hermes le
  2026-12-07 : son modèle principal est texte seul, la photo Telegram reste un fichier du
  container Hermes et l'agent n'y recevrait qu'une description écrite par un autre modèle, hors
  cascade vision, hors Journal des appels. Un tool MCP pour Hermes (question en texte seul, sans
  photo) fait l'objet d'une issue de suite.

## Options écartées

- **Tout sous la règle stricte de l'ADR 0008** : la photo ne sert plus qu'à choisir quelle partie
  de la fiche citer, le dialogue perd son intérêt.
- **Jugement du modèle autorisé sans garde-fou** : un seul traitement toxique noté « dangereux »
  vaut no-go (ADR 0011).
- **Amender l'ADR 0008 pour tout l'agent** : remet en cause le principe « agent sourcé » du PRD.
- **Un seul appel multimodal rédigeant l'Avis entier** : un modèle gratuit de vision écrirait la
  réponse sans séparer observation et formulation, et rien ne se mesurerait à part.
- **Avis comptés comme Conseils demandés** : amende l'ADR 0010 en pleine période, et expose S1 et
  S2 à un jugement non sourcé.
- **Photo reçue par Hermes** : voir « Canal ». Un pont de fichiers touche à la configuration de
  Hermes et au cache d'images qui conserve la photo.
- **Mise en file d'attente de la photo** : contredit la règle « photo jamais conservée » (PRD P8).

## Conséquences

- Nouveau terme du glossaire : **Avis**.
- Migration 0012 : table `avis_expert`, en ajout seul.
- ADR 0010 : la famille d'items notables s'élargit aux Avis pour la Notation, sans entrer dans les
  calculs S1-S4 de la période en cours.
- ADR 0011 : deux usages de plus dans le Journal des appels ; l'export figé les inclut.
- ADR 0004 : aucun tool MCP de plus dans cette livraison.
- Le déploiement est additif (migration, endpoint, écran, onglet du Journal) : il ne touche ni le
  polling, ni le réveil de Hermes, ni les calculs S1-S4. Un seul redéploiement, sur accord
  d'Arnaud, avec sauvegarde de la base avant la migration.
