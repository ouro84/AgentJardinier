# Hermes — toolset jardinier à la demande (guide ops)

Ce guide branche le toolset MCP d'AgentJardinier sur Hermes (ADR 0004) : consultation
(« ça va, les plantes ? ») et Déclarations (« j'ai arrosé le Grand Pothos ») depuis
WhatsApp/Telegram. Il est **exécuté par Arnaud** — les agents préparent, l'humain exécute.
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

Les 5 tools attendus : `get_states`, `get_advice`, `declare_care`, `get_history`,
`get_alerts`. Leurs descriptions portent les **noms canoniques des plantes** (l'Inventaire les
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
- N'invente jamais une donnée plante : si un outil répond une erreur, cite-la telle quelle.
- Historique : `get_history` ; états : `get_states` ; plantes hors zone : `get_alerts`.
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

## 5. Troubleshooting

| Symptôme | Première vérification | Suite |
|---|---|---|
| Container KO au boot | `docker logs agentjardinier` — « Field required » = clé LLM absente du `.env` du host | ajouter les 3 clés (voir `.env.example`), `docker compose up -d` |
| Tools injoignables | `curl http://localhost:8125/health` depuis le NAS | service redémarré ? compose up ? |
| 401 sur les tools | header `Authorization` exact dans la config Hermes | `Bearer ` + la valeur du `.env` du host, rien d'autre |
| Conseil en erreur « cascade LLM épuisée » | logs du container (log différencié config/quota/transitoire) | clés LLM valides ? quotas free tier ? la chaîne 5 maillons a tout refusé |
| Réponse lente (> 1 min) | normal : cascade LLM sur free tiers | timeout Hermes ≥ 400 s |

## 6. Repli : serveur stdio (si l'IHM changeait)

Le precedent Chronodrive (`stdio no-build`) reste le repli documenté : un proxy mince (un
fichier Python lancé par Hermes en `command:`/`args:`, protocole stdio vers Hermes, appels HTTP
vers l'API interne avec le bearer depuis une variable d'environnement) reprendrait les 5 tools à
l'identique. À ne construire que si l'entrée URL posait problème — la surface HTTP streamable
est le chemin acté (mesure du 2026-11-18 : Hermes lit `headers` sur les serveurs URL).
