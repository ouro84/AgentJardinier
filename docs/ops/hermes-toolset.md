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

Les 7 tools attendus : `get_states`, `get_advice`, `declare_care`, `get_history`,
`get_alerts` (M2a), puis `get_pending_alerts` et `get_recap` (M2b, jobs — voir § 5).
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
  arrosage, rempotage, taille, bouturage, engrais.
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
`"calendar":"loaded"` et les 7 tools apparaissent dans le toolset (un redéploiement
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
| Job silencieux | le container Hermes tourne ? | les 7 tools apparaissent dans le toolset ? `/health` d'abord |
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
