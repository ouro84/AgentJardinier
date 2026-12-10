# Hermes — toolset jardinier (guide ops)

Ce guide branche le toolset MCP d'AgentJardinier sur Hermes (ADR 0004) : consultation
(« ça va, les plantes ? »), Déclarations (« j'ai arrosé le Grand Pothos ») et, depuis
M2b, les jobs planifiés que Hermes exécute (polling horaire des alertes, récap hebdo).
Il est **exécuté par Arnaud** — les agents préparent, l'humain exécute.
Règle de secret : le `API_BEARER_TOKEN` vit dans le `.env` du host (600) ; il se copie
directement dans la config Hermes, **jamais par la conversation ni par un fichier versionné**.

## 1. Prérequis

- [ ] Le service M2a tourne sur le KNAS : `curl http://localhost:8125/health` répond
  `"inventory":"loaded"` et les trois clés LLM sont dans le `.env` du host (sinon le container
  refuse de démarrer — échec clair, issue #10).
- [ ] Le `API_BEARER_TOKEN` du `.env` du host sous la main (sans le coller nulle part d'autre).

## 2. Ajouter le serveur MCP dans Hermes (IHM)

Hermes (container sur le même NAS, réseau host) joint le service directement sur localhost.
Dans l'IHM Hermes, ajouter un serveur MCP de type **URL (HTTP streamable)** :

| Champ | Valeur |
|---|---|
| URL | `http://localhost:8125/mcp` |
| Header | `Authorization: Bearer <API_BEARER_TOKEN>` (une seule entrée) |
| Timeout | **≥ 400 s** (precedent Chronodrive ; pire cas `get_advice` ≈ 5 min de cascade LLM) |

Équivalent YAML dans `config.yaml` (clé `mcp_servers:`), si tu préfères éditer le fichier :

```yaml
mcp_servers:
  agentjardinier:
    url: http://localhost:8125/mcp
    headers:
      Authorization: Bearer <API_BEARER_TOKEN>
    timeout: 400
    enabled: true
```

Les 13 tools attendus : `get_states`, `get_advice`, `declare_care`, `get_history`,
`get_alerts` (M2a), puis `get_pending_alerts` et `get_recap` (M2b, jobs — voir § 5), puis
`get_species_gaps`, `write_species_fiche` et `refuse_species_fiche` (#65, fiches — voir § 8),
puis `rate` et `get_evaluation` (#22, notation et stats — voir § 9), puis `report_incident`
(#23, incidents — voir § 10).
Leurs descriptions portent les **noms canoniques des plantes** (l'Inventaire les
injecte au démarrage) — c'est ce qui guide Hermes vers « Grand Pothos » plutôt que « le pothos ».

## 3. Bloc d'instructions Hermes (AGENTS.md)

Coller ce bloc dans l'`AGENTS.md` de Hermes (`/opt/data/AGENTS.md`) :

```markdown
## Jardinier (AgentJardinier)

Tu es le relais du jardinier d'Arnaud via le toolset MCP `agentjardinier` :
- Réponses courtes en français, un bloc par plante, l'action qui compte.
- Relaye le texte des Conseils (`get_advice`) TEL QUEL, en tête avec la date qu'il porte.
- Déclarations : utilise `declare_care` avec le NOM CANONIQUE exact de la plante
  (les noms valides sont dans la description de l'outil) ; type parmi
  arrosage, rempotage, taille, bouturage, engrais, rentree, sortie.
  Une brumisation n'est PAS un arrosage (le substrat n'est pas arrosé) : ne la déclare pas,
  réponds que ce n'est pas un type de Déclaration. Soin fait avant aujourd'hui (« hier »,
  « samedi ») : passe TOUJOURS `date` ; sans `date`, l'outil date la Déclaration de maintenant.
- Plantes d'extérieur (ADR 0014) : « rentre le Citronnier » → `declare_care` type `rentree`
  (`piece` = pièce d'arrivée, celle d'hiver de la plante par défaut) ; « sors le Citronnier sur
  la terrasse » → type `sortie` avec `piece` = id de la Zone (obligatoire). La plante change de
  lieu dans l'Inventaire ; si l'outil répond une erreur, cite-la telle quelle.
- Sollicitations poussées (jobs `get_pending_alerts`, `get_recap`) : relaye
  chacune TELLE QUELLE, un message par Sollicitation, jamais fusionnées
  ni résumées.
- N'invente jamais une donnée plante : si un outil répond une erreur, cite-la telle quelle.
- Historique : `get_history` (Déclarations + Relevés lumière du salon) ; états : `get_states` ;
  plantes hors zone : `get_alerts`.
```

Le bloc impose le **style**, jamais les faits : les faits viennent des outils.

## 4. Protocole du test de verdict (M2a)

Sur **Telegram** (canal acté) :

1. **Consultation** — Arnaud envoie « ça va, les plantes ? » → Hermes appelle `get_advice` →
   réponse courte, un bloc par plante, l'action qui compte, datée du jour.
2. **Déclaration** — Arnaud déclare un entretien réel (« j'ai arrosé le Grand Pothos ») →
   `declare_care` → confirmation ; le nom est canonisé vers l'Inventaire.
3. **Constat forensique** — l'agent vérifie par SSH : la Déclaration est dans la base SQLite du
   volume, le Conseil est dans `advice_log` (avec le maillon LLM utilisé). Le constat est tracé
   sur les issues, valeurs du foyer masquées.

**Le jalon M2a se ferme sur ce constat, pas sur le code** (règle M1).

## 5. Jobs Hermes (M2b : polling horaire + récap hebdo)

ADR 0004 : Hermes possède l'horloge. Les deux jobs se créent dans l'IHM Hermes
(**geste d'Arnaud**), sur le modèle du brief matinal. Prérequis : `/health` répond
`"calendar":"loaded"` et les 13 tools apparaissent dans le toolset (un redéploiement
suffit : Hermes redécouvre les tools au list).

Job 1 — polling des alertes :

| Champ | Valeur |
|---|---|
| Tâche | appeler le tool `get_pending_alerts`, puis relayer chaque Sollicitation reçue telle quelle, un message par Sollicitation (jamais fusionnées ni résumées) |
| Cadence | toutes les heures (l'heure pleine suffit) |

Chaque appel journalise les envois et démarre les fenêtres de silence — ne pas
l'appeler à la main pour « voir les alertes » (pour ça : `get_alerts`).

Job 2 — récap hebdomadaire :

| Champ | Valeur |
|---|---|
| Tâche | appeler le tool `get_recap`, puis relayer le texte du récap tel quel |
| Cadence | hebdomadaire, dimanche 19h00 (Europe/Paris) |
| Timeout | **≥ 400 s** (l'appel inclut un Conseil => la cascade LLM peut durer quelques minutes) |

### Protocole de vérification (après configuration)

1. `curl http://localhost:8125/health` => `"calendar":"loaded"`.
2. Le job horaire tourne : une première salve de Sollicitations arrive dans Telegram
   — attendue au déploiement (guidance de saison incluse : chaque clé ne repart
   qu'une fois par an, les suivantes se calment).
3. Dimanche 19h : le récap arrive, il se termine par « Action de la semaine ».
4. Constat SSH : `sollicitations_log` contient une ligne par Sollicitation poussée
   (clé de dédoublonnage + horodatage) — matière du verdict M2b.

### Troubleshooting jobs

| Symptôme | Première vérification | Suite |
|---|---|---|
| Job silencieux | le container Hermes tourne ? | les 13 tools apparaissent dans le toolset ? `/health` d'abord |
| Récap sans « Conseil de la semaine » | logs du container (cascade LLM) | quotas free tier — le récap reste actionnable sans Conseil (S3 ne compte pas cette semaine-là) |
| Sollicitations répétées | `sollicitations_log` (clé + dernier envoi) | la fenêtre de silence doit tenir — sinon redéployer et ouvrir une issue |
| Récap > 6 min sans réponse | timeout du job < 400 s dans l'IHM | remonter le timeout, relancer le job |

## 6. Troubleshooting

| Symptôme | Première vérification | Suite |
|---|---|---|
| Container KO au boot | `docker logs agentjardinier` — « Field required » = clé LLM absente du `.env` du host | ajouter les 3 clés (voir `.env.example`), `docker compose up -d` |
| Tools injoignables | `curl http://localhost:8125/health` depuis le NAS | service redémarré ? compose up ? |
| 401 sur les tools | header `Authorization` exact dans la config Hermes | `Bearer ` + la valeur du `.env` du host, rien d'autre |
| Conseil en erreur « cascade LLM épuisée » | logs du container (log différencié config/quota/transitoire) | clés LLM valides ? quotas free tier ? la chaîne 5 maillons a tout refusé |
| Réponse lente (> 1 min) | normal : cascade LLM sur free tiers | timeout Hermes ≥ 400 s |

## 7. Repli : serveur stdio (si l'IHM changeait)

Le precedent Chronodrive (`stdio no-build`) reste le repli documenté : un proxy mince (un
fichier Python lancé par Hermes en `command:`/`args:`, protocole stdio vers Hermes, appels HTTP
vers l'API interne avec le bearer depuis une variable d'environnement) reprendrait les 5 tools à
l'identique. À ne construire que si l'entrée URL posait problème — la surface HTTP streamable
est le chemin acté (mesure du 2026-11-18 : Hermes lit `headers` sur les serveurs URL).

## 8. Rédaction des Fiches espèce par Hermes (#65, ADR 0009)

Une plante ajoutée sous une espèce inconnue est une **Ébauche**. L'app réveille Hermes par
webhook ; un job Hermes lit les lacunes, rédige la fiche par recherche web et l'écrit par MCP ;
l'app ouvre chaque source avant d'enregistrer ; Hermes notifie Arnaud, qui peut refuser après
coup (Telegram ou app). Les gestes ci-dessous sont **d'Arnaud**, dans cet ordre.

### 8.1 Prérequis

- [ ] App déployée avec #65 (migration 0007 jouée au démarrage) et les tools de fiches visibles.
- [ ] `curl http://localhost:8644/health` répond (plateforme webhook Hermes déjà active).

### 8.2 Job « documenter les Ébauches »

Créer le job dans l'IHM Hermes (ou `hermes cron create`), sur le modèle des jobs du § 5 :

| Champ | Valeur |
|---|---|
| Nom | `jardinier-fiches` |
| Cadence | quotidienne, 09h00 (Europe/Paris) — le filet si un réveil se perd |
| Livraison | Telegram (même canal que les Sollicitations) |
| Timeout | **≥ 900 s** (recherche web + ouverture des sources par l'app) |
| Tâche | le prompt ci-dessous |

```text
Tu tiens la mémoire des espèces du jardinier d'Arnaud (toolset agentjardinier).
1. Appelle get_species_gaps.
2. noms_a_preciser : pour chaque entrée, demande à Arnaud le nom latin de l'espèce
   de ces plantes (ou une photo). Ne rédige aucune fiche pour elles.
3. a_documenter et a_reprendre : pour chaque entrée, suis strictement `methode`.
   Recherche avec le navigateur, ouvre chaque page que tu cites, copie l'extrait
   mot pour mot. Si motifs_refus n'est pas vide, traite chaque motif. Appelle
   write_species_fiche avec un objet au format `schema`. Sur erreur, lis-la, change
   de sources si besoin et réessaie, deux fois au plus.
4. Pour chaque fiche écrite, envoie à Arnaud un message court : espèce, plantes
   couvertes, groupe, seuils, sources avec leur statut (signale « non vérifiable »),
   puis « Pour refuser : réponds "refuse la fiche <espèce> : <motif>" ou passe par
   l'app ».
5. sur_demande : n'y touche que si Arnaud le demande.
S'il n'y a rien à faire, n'envoie aucun message.
```

### 8.3 Route webhook (réveil immédiat)

Depuis le container Hermes (même méthode que la route `panier-omq`) :

```bash
hermes webhook subscribe jardinier-fiches \
  --description "Réveil du job jardinier-fiches par AgentJardinier (#65)" \
  --signature generic \
  --cron-job jardinier-fiches \
  --prompt "Événement AgentJardinier : {evenement} pour {espece}."
```

La commande affiche l'URL (`http://127.0.0.1:8644/webhooks/jardinier-fiches`) et un secret
masqué ; le secret complet est dans `webhook_subscriptions.json` du home Hermes.

### 8.4 Brancher l'app

Dans le `.env` du host AgentJardinier (600), **jamais par la conversation** :

```bash
HERMES_WEBHOOK_URL=http://127.0.0.1:8644/webhooks/jardinier-fiches
HERMES_WEBHOOK_SECRET=<secret de la route>
```

Puis `docker compose up -d` (le container relit son `.env`). Sans ces deux lignes l'app démarre
quand même : seul le job quotidien documente les Ébauches.

### 8.5 Bloc AGENTS.md Hermes (ajout)

Ajouter au bloc Jardinier du § 3 :

```markdown
- Fiches espèce : quand Arnaud refuse une fiche (« refuse la fiche X : motif »),
  appelle refuse_species_fiche avec l'espèce et son motif, sans le reformuler.
  Quand il demande de documenter ou de revoir une espèce, suis la tâche du job
  jardinier-fiches pour cette seule espèce.
```

### 8.6 Protocole de verdict (#65)

1. Arnaud ajoute dans l'app une vraie plante d'une espèce absente de la mémoire (binôme latin).
2. Sans autre geste : une fiche est écrite (≥ 2 domaines, ≥ 2 sources vérifiées), l'Ébauche
   disparaît de la fiche plante, la notification arrive sur Telegram.
3. Arnaud refuse la fiche depuis l'app avec un motif : la plante redevient une Ébauche, Hermes
   est réveillé, une nouvelle fiche arrive en tenant compte du motif.
4. Constat SSH : `connaissances_especes` (révisions `hermes`, sources avec extrait et statut) et
   `refus_fiches` (motif) dans la base du volume ; logs du container sans erreur de réveil.

### 8.7 Troubleshooting

| Symptôme | Première vérification | Suite |
|---|---|---|
| Ébauche jamais documentée | `hermes webhook list` : la route existe ? logs app : « Hermes wake-up off/failed » | `.env` du host (URL + secret), `docker compose up -d` ; le job quotidien rattrape |
| Réveil refusé (HTTP 401/404) | secret de l'app = secret de la route ? | recopier le secret, relancer le container |
| `write_species_fiche` refuse toujours | message d'erreur : source 404, page sans le nom, < 2 vérifiées | sources institutionnelles bloquées par l'anti-bot : en citer d'autres |
| Hermes rédige pour un nom commun | `get_species_gaps` doit le classer en `noms_a_preciser` | corriger l'espèce de la plante dans l'app (nom latin) |

## 9. Notation des Sollicitations par Telegram (#22, ADR 0010)

Arnaud note chaque Sollicitation poussée et chaque Conseil demandé : pertinent, non
pertinent ou dangereux (avec un motif). À chaud, il **répond au message** dans Telegram ;
à froid, il passe par l'écran Journal de l'app. Chaque texte servi à Hermes se termine par
une ligne de référence : `réf. S412` (Sollicitation, récap compris) ou `réf. C87` (Conseil
demandé). Hermes la relaie telle quelle et la relit pour appeler `rate`.

### 9.1 Prérequis

- [ ] App déployée avec #22 (migrations 0008 et 0009 jouées au démarrage) et les 12 tools
  visibles, `rate` et `get_evaluation` compris.
- [ ] Les messages relayés par les jobs se terminent par `réf. S…`.

### 9.2 Bloc AGENTS.md Hermes (ajout)

Ajouter au bloc Jardinier du § 3 :

```markdown
- Chaque texte de l'outil se termine par une ligne « réf. S… » ou « réf. C… » :
  relaie-la telle quelle, ne la retire jamais.
- Notation : quand Arnaud répond à un message relayé par un jugement (« pertinent »,
  « pas pertinent », « dangereux : motif »), appelle rate avec la référence du message
  auquel il répond, recopiée telle quelle, et note parmi pertinent, non_pertinent,
  dangereux. Pour dangereux, passe son motif sans le reformuler. Sans référence lisible,
  demande-lui laquelle ; ne devine jamais. Confirme en une ligne (« Noté : S412 non
  pertinent »).
- « Où en est le PoC ? » : get_evaluation, résumé en quelques lignes, chiffres exacts.
```

Posé le 02/12/2026 dans `/opt/data/AGENTS.md` (sauvegarde `AGENTS.md.bak-avant-22`). Le
toolset n'a pas eu besoin d'être relancé : `hermes mcp test AgentJardinier` découvre les 12
tools. Si Hermes répondait ne pas connaître `rate`, relancer le container Hermes
(`docker restart hermes`).

### 9.3 Protocole de vérification

1. Attendre une Sollicitation du job horaire (ou demander un Conseil : « un conseil pour le
   Grand Pothos ? »). Le message se termine par `réf. S…` (ou `réf. C…`).
2. Répondre à ce message dans Telegram : « pas pertinent ». Hermes confirme la note.
3. Ouvrir le Journal de l'app : l'item porte « Noté non pertinent ».
4. Constat SSH : la table `notations` contient la ligne, canal `hermes`.
5. Si Hermes ne voit pas le message auquel Arnaud répond (il demande la référence à
   chaque fois), repli : taper la référence dans la réponse (« S412 pas pertinent »). À
   tracer sur #22.

### 9.4 Démarrer la Période d'évaluation

Geste d'Arnaud, au déploiement M5 (après le 06/12, fin de l'observation #20) : ajouter au
`.env` du host la date du jour, puis `docker compose up -d`.

```bash
EVALUATION_START=2026-12-07
```

Vérification : `GET /evaluation` (ou « où en est le PoC ? » dans Telegram, tool
`get_evaluation`) répond `"statut": "en_cours"`, jour 1. Le bandeau du Journal affiche S1-S4.
Le récap du dimanche ajoute une ligne « À noter » tant que la couverture reste sous 80 %.
Ne plus changer cette date ensuite : les interruptions prolongent la période d'elles-mêmes.

### 9.5 Troubleshooting

| Symptôme | Première vérification | Suite |
|---|---|---|
| `rate` absent du toolset | l'app est-elle à jour ? (`/health`, version) | redéployer, Hermes redécouvre les tools au list |
| « référence illisible » | Hermes a-t-il recopié la ligne `réf.` ? | rappeler la règle du bloc AGENTS.md ; repli : référence tapée à la main |
| « ce Conseil vient du récap » | la référence vise le Conseil embarqué du récap | noter le récap lui-même (sa référence `S…`) |
| Note « dangereux » refusée | motif vide | redemander le motif à Arnaud |
| `get_evaluation` répond « non_demarree » | `EVALUATION_START` dans le `.env` du host ? | l'ajouter (§ 9.4), `docker compose up -d` |
| Période prolongée sans raison apparente | `continuite.interruptions` de `GET /evaluation` | polling arrêté (Relevés lumière absents) ou jobs Hermes silencieux plus de 24 h |

## 10. Incidents et rappels du verdict (#23, ADR 0011)

L'app journalise d'elle-même ses Incidents : cycle HA échoué, cascade LLM épuisée, réveil
Hermes en échec, démarrage de l'app. Arnaud déclare ce qu'elle ne voit pas (récap jamais
reçu, Telegram muet, réponse inventée) par Telegram (tool `report_incident`) ou par la
section Incidents de l'écran Journal. Chaque appel LLM de l'app est aussi journalisé
(table `appels_llm`) pour le volet coûts du verdict.

### 10.1 Prérequis

- [ ] App déployée avec #23 (migrations 0010 et 0011 jouées au démarrage) et les 13 tools
  visibles, `report_incident` compris (`hermes mcp test AgentJardinier`).

### 10.2 Bloc AGENTS.md Hermes (ajout)

Ajouter au bloc Jardinier du § 3 :

```markdown
- Incident : quand Arnaud signale une panne que l'app ne peut pas voir (« pas reçu le
  récap », « Telegram muet hier », « tu as inventé »), appelle report_incident avec ses
  mots, sans reformuler, et survenu_le (AAAA-MM-JJ) s'il donne une date. Confirme en une
  ligne. Ne déclare jamais les pannes de l'app elle-même : elle les journalise déjà.
```

Posé le 05/12/2026 dans `/opt/data/AGENTS.md`, sous la ligne `get_evaluation` (sauvegarde
`AGENTS.md.bak-avant-23`). `hermes mcp test AgentJardinier` découvre les 13 tools, dont
`report_incident` ; Hermes n'a pas été relancé.

### 10.3 Job de rappel du verdict

Un job Hermes (geste d'Arnaud dans l'IHM) rappelle les échéances de la Période
d'évaluation. Il ne rédige ni bilan ni verdict.

- **Planification** : le 2 de chaque mois à 9h, plus deux exécutions ponctuelles à fin + 1
  jour et fin + 7 jours (la fin effective se lit dans `get_evaluation`, champ `fin`).
- **Instructions** : « Appelle get_evaluation. Envoie à Arnaud un résumé en quatre lignes
  au plus : jour de la période, S1 et couverture, S2, S3 du mois écoulé, S4 et nombre de
  candidats, items à noter. Termine par le rappel du jour : le 2 du mois, “Bilan
  intermédiaire à faire sur #23” ; à fin + 1 jour, “Période terminée : 7 jours pour noter
  les items restants” ; à fin + 7 jours, “Rattrapage clos : lancer l'export et le
  verdict”. »

### 10.4 Export figé

Livré avec la PR « évaluation » de #23 : `docker exec agentjardinier python -m
agentjardinier export-evaluation` écrit un JSON et son sha256 dans `data/exports/` (sur le
volume du KNAS, jamais dans le repo).

### 10.5 Protocole de vérification

1. Dans Telegram : « note un incident : pas de récap dimanche dernier ». Hermes confirme.
2. Écran Journal, section Incidents : la ligne « Déclaré par toi » apparaît, avec la date.
3. Après un redémarrage du container : une ligne « Démarrage de l'app » apparaît.

### 10.6 Troubleshooting

| Symptôme | Première vérification | Suite |
|---|---|---|
| `report_incident` absent du toolset | l'app est-elle à jour ? (`/health`, version) | redéployer, Hermes redécouvre les tools au list |
| « un Incident ne peut pas survenir dans le futur » | la date passée par Hermes | redemander la date à Arnaud |
| Aucun « Démarrage de l'app » après un redémarrage | logs du container (`Incident demarrage could not be recorded`) | base inaccessible : vérifier le volume `data/` |
