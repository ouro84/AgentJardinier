# KNAS — préparation du host (guide ops)

Ce guide prépare le KNAS pour le déploiement M1 (container unique, ADR 0003). Il est **exécuté
par Arnaud** — les agents préparent, l'humain exécute. Règle de secret (`AGENTS.md`) : le token
et l'adresse réelle vivent uniquement dans le `.env` du host ; ils ne transitent **jamais** ni
par la conversation ni par le repo. Aucune valeur réelle n'apparaît dans ce guide, seulement des
patterns.

Prérequis : accès SSH admin au KNAS (QTS) ; HA Container déjà en marche sur le port 8123
(mesuré, `SPEC.md`).

## 1. Vérifier l'outillage du host

Se connecter au KNAS :

```bash
ssh <compte-admin>@<adresse-du-knas>
```

Vérifier les trois outils, un par un :

```bash
uv --version
docker --version
docker compose version
```

Résultats attendus :

| Outil | Attendu | Si absent |
|---|---|---|
| `uv` | une version récente (uv 0.x) | installer : `curl -LsSf https://astral.sh/uv/install.sh \| sh` puis rouvrir la session |
| `docker` | Docker 20.10+ — HA Container tourne déjà dessus, il devrait être là | passer par Container Station (App Center QTS) |
| `docker compose` | Docker Compose **v2** (plugin) | si seul `docker-compose --version` répond (v1 standalone), noter la version — les versions QTS livrent souvent du v1 ancien ; le compose du projet cible v2 |

**Vérifié le 2026-11-17 sur le KNAS (QTS 5.2.11)** : uv 0.13.9, Docker 27.1.2-qnap8, Docker
Compose v2.29.1 (plugin, pas de v1). Notes d'exécution :

- **Session interactive obligatoire pour le PATH** : sur QTS, les binaires Docker vivent dans
  `/share/CACHEDEV1_DATA/.qpkg/container-station/bin` et n'entrent dans le PATH que via
  `/etc/profile`, lu par les shells de **login** — donc par une session SSH interactive. Un
  `ssh nas-hermes 'docker --version'` non-interactif donne un **faux négatif** (« command not
  found ») : pour tester à distance, forcer un shell de login (`ssh nas-hermes bash -l`).
- L'installateur `uv` place les binaires dans `~/.local/bin` et **crée lui-même** `~/.profile`
  (qui source `~/.local/bin/env`) — rien d'autre à configurer ; home `/share/homes/<user>`,
  persistant.
- `docker ps` fonctionne sans `sudo` pour un compte administrateur.

## 2. Créer le `.env` du host

Dans le répertoire de déploiement de ton choix — celui où vivra le `docker-compose.yml` de #4 —
récupérer le gabarit versionné et le copier :

```bash
mkdir -p <repertoire-de-deploiement>
cd <repertoire-de-deploiement>
curl -o .env.example https://raw.githubusercontent.com/ouro84/AgentJardinier/main/.env.example
cp .env.example .env
```

Éditer `.env` et remplir **deux** clés :

```bash
nano .env   # ou l'éditeur de ton choix
```

- `HA_BASE_URL` : l'URL de base de l'instance HA — forme LAN (`http://<adresse-lan>:8123`) ou
  forme tailnet, au choix. C'est **la même valeur** que celle de ton `.env` local. Deux pièges
  (vécus, 2026-11-17) : **port obligatoire** dans l'URL, **pas de slash final** — un slash final
  combiné aux chemins ajoutés par le code (`$HA_BASE_URL/api/`) produit `//api/`, qui répond
  404. Vérifier les permissions après copie (`chmod 600 .env`).
- `HA_TOKEN` : le long-lived access token — **il vit déjà dans ton `.env` local**. Le transfert
  est ton geste : copier-coller directement dans l'éditeur SSH (ou `scp` du `.env`), jamais par
  la conversation, jamais par un fichier versionné.
- `POLL_INTERVAL_MINUTES` : ne rien faire — clé optionnelle, défaut 60 acté (issue #4).

Verrouiller les permissions :

```bash
chmod 600 .env
```

## 3. Vérifier la joignabilité de HA (lecture seule, GET)

Depuis le KNAS, sans coller le token dans l'historique du shell — on *source* le `.env` :

```bash
set -a; source .env; set +a
curl -s -o /dev/null -w "%{http_code}\n" -H "Authorization: Bearer $HA_TOKEN" "$HA_BASE_URL/api/"
```

Attendu : `200` (le corps de `/api/` répond « API running. »). Un `401` signale un token faux ou
expiré ; un timeout signale une adresse injoignable depuis le KNAS (forme LAN vs tailnet).

**Piège Windows (vécu, 2026-11-17)** : un `.env` copié par `scp` depuis Windows peut arriver
avec des fins de ligne CRLF — le `\r` se colle à la dernière valeur et casse le curl
(`000`, jamais de réponse HTTP). Normaliser après copie :

```bash
sed -i 's/\r$//' .env
```

## 4. Checklist finale

- [x] `uv`, `docker`, `docker compose` répondent avec leur version (§ 1 — vérifié 2026-11-17)
- [x] `.env` du host créé, deux clés remplies, permissions 600 (§ 2 — vérifié 2026-11-17)
- [x] `GET /api/` renvoie `200` depuis le KNAS (§ 3 — vérifié 2026-11-17, après normalisation CRLF et retrait du slash final)
- [x] Aucune valeur réelle n'a transité par le repo ni par une conversation (diagnostics aux valeurs masquées : booléens, codes HTTP, formes redirigées)

Une fois cette checklist verte, M1 peut déployer : le `docker-compose.yml` de #4 consommera ce
`.env` tel quel.
