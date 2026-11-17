# AgentJardinier

PoC d'agent IA d'accompagnement au jardinage : lit les Sources domotiques (Home Assistant,
lecture seule) et produit des États climatiques — premier maillon de la Boucle
(sources → analyse → conseil), en Mode dégradé.

## Démarrage (développement)

```bash
uv sync
uv run agentjardinier   # exige HA_BASE_URL, HA_TOKEN et API_BEARER_TOKEN (échec clair sinon)
```

Surfaces (issue #4) : `GET /health` (ouvert, sans secret) et `GET /states` (bearer).
Port interne 8000 ; le compose publie 8125.

## Tests

```bash
uv run pytest
```

Zéro réseau : les tests tournent sur les fixtures de `tests/fixtures/` (protocole dans
`SPEC.md`).

## Déploiement KNAS

Voir `docs/ops/knas-setup.md` : `.env` du host (5 clés documentées dans `.env.example`),
`docker compose up -d --build`, healthcheck sur `/health`.

## Lecture d'ancrage

`CONTEXT.md` (glossaire fait loi) · `SPEC.md` (vérité mesurée HA) · `ROADMAP.md` ·
`PRD.md` · `docs/adr/`.
