<p align="center">
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/licence-PolyForm%20Noncommercial-blue" alt="Licence PolyForm Noncommercial 1.0.0"></a>
  <img src="https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white" alt="Python 3.13 et plus">
</p>

# AgentJardinier

AgentJardinier est un agent IA qui suit les plantes d'une maison, à l'intérieur comme dehors, et leur donne des conseils d'entretien en français. Il lit le climat de chaque pièce et la météo dans Home Assistant, juge avec des règles simples si une plante est mal lotie (air sec, froid, gel prévu), puis fait rédiger le conseil par un modèle de langage.

C'est un PoC (preuve de concept) conçu pour l'installation de son auteur, avec un seul utilisateur. Le code est public pour être lu et adapté, pas pour s'installer tel quel chez toi (voir les prérequis).

## Ce que fait AgentJardinier

L'agent tourne en continu sur un NAS, sans capteur d'humidité du sol. Dans la documentation du projet, ce fonctionnement s'appelle le mode dégradé : le climat de chaque pièce, la météo et ce que l'auteur déclare (« j'ai arrosé », rempotage, taille) remplacent la mesure directe.

Le fonctionnement tient dans une boucle en trois temps, que la documentation appelle la Boucle :

1. Les sources sont les données d'entrée : les thermostats de chaque pièce, la météo, et une caméra qui sert à relever la lumière sur la zone des plantes. Home Assistant est lu en lecture seule, un cycle de polling toutes les 60 minutes par défaut.
2. Des règles déterministes, testées, transforment ces mesures en états : air sec, froid, gel prévu... Un état est un constat discret sur une plante, pas une alerte.
3. Un modèle de langage rédige le conseil à partir des états, de l'inventaire des plantes et de l'historique d'entretien. Il formule, il ne décide pas. Le conseil s'appuie sur une fiche par espèce, avec ses sources citées, jamais sur la seule mémoire du modèle.

Autour de cette boucle :

- L'agent prend l'initiative : récap hebdomadaire, alertes (état hors zone, entretien en retard) et guidance saisonnière (« c'est le moment de rempoter ton Ficus »). Il passe par Hermes, la passerelle WhatsApp et Telegram de l'auteur. L'app expose un serveur MCP (13 outils) que Hermes appelle, et Hermes lance les jobs planifiés.
- Une interface web, servie par la même app et accessible derrière un tailnet (le réseau privé de l'auteur) : inventaire des plantes, fiche de chaque plante avec son historique, observatoire de la Boucle, journal de pertinence, page pour poser une question à l'expert (avec photo éventuelle), plan de la maison et du jardin avec la position des plantes. Le code PIN de connexion est le jeton bearer de l'API.
- Les plantes d'extérieur : une pièce extérieure dont le climat est la météo met.no, découpée en zones (exposition, abri), avec des états sur prévisions (gel prévu, vent fort, orage ou grêle). La pluie repousse le conseil d'arrosage.
- Un journal de pertinence : chaque message de l'agent et chaque conseil demandé reçoit une note (pertinent, non pertinent ou dangereux), et ces notes nourrissent le verdict du PoC.
- Trois ajouts : le préremplissage de l'inventaire à partir d'une photo (expérimental), les illustrations d'espèces générées une fois par Cloudflare Workers AI (optionnel) et les fiches d'espèces que Hermes rédige quand une espèce est inconnue.

## État du projet

Le PoC vise à prouver la Boucle en mode dégradé sur trois mois de service continu, avec quatre critères posés dans le PRD : au moins 90 % de messages jugés pertinents, aucun conseil dangereux, au moins un conseil proactif et actionnable par mois, au moins un cas où plusieurs facteurs se combinent et qu'aucune règle Home Assistant ne produirait. Le verdict est un go (un nouveau ROADMAP produit) ou un no-go (leçons apprises).

D'après les jalons GitHub, au 11 décembre 2026 :

- M1 (boucle de lecture), M2a (conseil à la demande), M2b (l'agent prend l'initiative) et M3 (interface et authentification) sont fermés.
- M0 (mesures de découverte) et M4 (source image, mémoire sourcée) n'ont plus d'issue ouverte, mais les jalons ne sont pas fermés sur GitHub.
- M5 (évaluation) est ouvert. D'après `docs/evaluation/verdict-poc.md`, la période de trois mois a commencé le 2 décembre 2026 et sa fin nominale est le 2 mars 2027. Il reste l'issue #23, le document de verdict.
- M6 (plantes d'extérieur) est ouvert, en parallèle de M5. Huit issues sont fermées, l'issue #123 reste ouverte.

Après le PoC, `ROADMAP.md` liste des pistes non planifiées : capteurs de sol, publication des conseils dans Home Assistant, ouverture au foyer.

## Prérequis

AgentJardinier est écrit pour la maison de son auteur. Pour le faire tourner ailleurs, il faut adapter du code et des fichiers de configuration, pas seulement des variables d'environnement.

- Python 3.13 et [uv](https://docs.astral.sh/uv/).
- Une instance Home Assistant joignable, avec un jeton d'accès longue durée. Le projet n'écrit rien dans Home Assistant. Sa seule requête qui n'est pas une lecture est l'appel du service `weather.get_forecasts`, qui renvoie les prévisions météo.
- Les entités de l'auteur : des thermostats Airzone (une entité `climate.*` par pièce mesurée), l'entité météo met.no `weather.forecast_maison`, une caméra Netatmo intérieure pour le relevé de lumière et l'entité soleil `sun.sun`. Ces identifiants sont écrits dans `src/agentjardinier/sources.py` et dans `config/` ; `SPEC.md` décrit comment ils ont été mesurés.
- Trois clés d'API de modèles de langage, requises au démarrage : OpenRouter, la plateforme API z.ai (pas la clé « coding plan ») et Google AI Studio. Les modèles par défaut sont gratuits et essayés l'un après l'autre : si le premier échoue, le suivant prend le relais.
- Le contenu de `config/` (`inventory.yaml`, `rooms.yaml`, `plans.yaml`, `thresholds.yaml`, `calendar.yaml`) décrit les plantes et la maison de l'auteur : à remplacer par les tiens.
- Pour recevoir les messages de l'agent : Hermes, le seul canal de poussée prévu par le PRD.
- Pour construire l'interface web : Node 22 (celui du Dockerfile).

## Démarrage (développement)

```bash
cp .env.example .env   # puis remplis les clés obligatoires ci-dessous
uv sync
uv run agentjardinier
```

Six variables sont obligatoires, l'app refuse de démarrer avec un message clair par variable manquante :

- `HA_BASE_URL` : l'URL de Home Assistant, avec le port et sans slash final.
- `HA_TOKEN` : le jeton d'accès longue durée.
- `API_BEARER_TOKEN` : le jeton de l'API, qui sert aussi de code PIN dans l'interface (4 chiffres, à réserver à un accès derrière un tailnet).
- `OPENROUTER_API_KEY`, `ZAI_API_KEY`, `GOOGLE_API_KEY` : les trois clés des modèles de langage.

Le reste est optionnel et documenté dans `.env.example` : intervalle de polling (15 à 60 minutes, 60 par défaut), rétention des données, modèles, date de début de la période d'évaluation, réveil de Hermes, illustrations Cloudflare.

L'app écoute sur le port 8000 (`LISTEN_PORT`). Le compose la fait écouter sur 8125. Deux surfaces de base :

```bash
curl http://localhost:8000/health                                                  # ouverte, sans secret
curl -H "Authorization: Bearer $API_BEARER_TOKEN" http://localhost:8000/states     # les états courants
```

`/states` répond 503 tant que le premier cycle de polling n'a stocké aucune mesure. Les autres routes de l'API et le serveur MCP (`/mcp`) demandent le même jeton bearer.

L'interface web vit dans `ui/` (Next.js, export statique). L'app la sert quand `STATIC_DIR` pointe vers l'export. En développement, lance `npm run dev` dans `ui/` et mets `UI_DEV_ORIGIN=http://localhost:3000` dans le `.env`.

## Tests

```bash
uv run pytest
```

Aucun test n'ouvre de connexion réseau : ils tournent sur les fixtures de `tests/fixtures/`, des réponses réelles de Home Assistant dont les valeurs ont été remplacées par des valeurs plausibles et non personnelles (protocole dans `SPEC.md`). Les tests de l'interface se lancent dans `ui/` avec `npm ci --legacy-peer-deps`, puis `npm test`.

Le dépôt n'a pas de CI : lance les tests toi-même avant de proposer un changement.

## Déploiement

Chez l'auteur, l'app tourne dans un seul container sur son NAS QNAP (le « KNAS » de la documentation). Le service doit vivre sur un réseau qui joint Home Assistant en privé : Home Assistant n'est exposé nulle part, l'accès passe par le tailnet.

Le guide `docs/ops/knas-setup.md` prépare le host : outils à vérifier, création du `.env` à partir de `.env.example` (permissions 600), test de joignabilité de Home Assistant. Ensuite :

```bash
docker compose up -d --build
```

Le Dockerfile construit l'interface avec Node, puis ne garde que l'export statique dans l'image finale (Python 3.13 slim). Le compose utilise le réseau de l'hôte, monte `./data` et `./config` en volumes et surveille `/health`. Le guide `docs/ops/hermes-toolset.md` branche le serveur MCP sur Hermes.

## Documentation

- [CONTEXT.md](CONTEXT.md) : le glossaire du projet (Boucle, mode dégradé, source, état, conseil, inventaire...).
- [SPEC.md](SPEC.md) : les entités et endpoints Home Assistant tels qu'ils ont été mesurés.
- [PRD.md](PRD.md) : la vision, le critère de succès, les parcours et les fonctionnalités.
- [ROADMAP.md](ROADMAP.md) : les jalons M0 à M6.
- [docs/adr/](docs/adr/) : les décisions d'architecture.
- [docs/ops/](docs/ops/) : les guides de déploiement (KNAS, Hermes).
- [docs/design/ecrans.md](docs/design/ecrans.md) et [DESIGN.md](DESIGN.md) : les écrans de l'interface et son design system.
- [docs/knowledge/](docs/knowledge/) : la connaissance de domaine d'amorce (25 fiches d'espèces sourcées).
- [AGENTS.md](AGENTS.md) : les règles de travail pour les agents de code (OpenCode, Claude, Hermes) qui contribuent au repo. [CLAUDE.md](CLAUDE.md) se contente d'y renvoyer.

## Avertissement

AgentJardinier est un projet perso, sans lien avec Home Assistant, Airzone, Netatmo, met.no ni les fournisseurs de modèles cités. Les marques appartiennent à leurs propriétaires.

Des modèles de langage gratuits rédigent les conseils, et un seul utilisateur juge le PoC : un conseil peut être faux. Les règles qui calculent les états sont testées. La licence exclut toute garantie.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE.md) : tu peux utiliser, modifier et partager le code à des fins non commerciales. Toute utilisation commerciale est interdite.
