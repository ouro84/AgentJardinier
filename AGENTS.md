# AGENTS.md

Instructions pour tout agent de code (OpenCode, Claude, Hermes) travaillant dans ce repo.

## Le projet

PoC d'un agent IA d'accompagnement au jardinage : plantes d'intérieur d'abord, extérieures ensuite
(jalon M6, #123).
L'agent lit les Sources de données de la domotique (climat, météo, images) via l'API REST de Home
Assistant (HA) et les traduit en conseils d'entretien (arrosage, lumière, rempotage…).

La **boucle** — Sources HA → analyse → conseil — est le cœur du PoC : chaque contribution fait
avancer la boucle ou l'affermir. Le plus simple qui prouve la boucle l'emporte toujours sur
l'architecture préparée pour plus tard. Les plantes d'extérieur (M6) réutilisent la boucle telle quelle, sans second moteur.

## Ordre de lecture

1. `CONTEXT.md` — le glossaire fait loi : `Boucle`, `Mode dégradé`, `Source`, `Déclaration`,
   `État d'une plante`, `Conseil`, `Inventaire`. Utilise ces termes tels quels ; propose un terme
   nouveau plutôt qu'un synonyme flou.
2. `docs/adr/` — les décisions archi (mode dégradé, moteur hybride, container unique KNAS, canal
   MCP/Hermes, polling REST, LLM free-tier, inventaire YAML). Un changement qui contredit un ADR
   se signale et s'arrête ; les agents n'éditent pas les ADR.
3. `SPEC.md` — la vérité sur les entités/endpoints HA **mesurés**. Ne jamais inventer un
   `entity_id`, une unité ou un état : mesurer d'abord (appel API réel), puis enregistrer la
   découverte dans `SPEC.md` avec la fixture correspondante.

## Home Assistant — la source de données

- Polling REST **lecture seule** (ADR 0005) : ne jamais appeler un service ni écrire un état sans
  accord explicite d'Arnaud. Seule exception : `weather.get_forecasts` (ADR 0015).
- Le token d'accès HA est un secret : jamais en dur, jamais en log, jamais en test. Il vit dans
  `.env` (gitignoré) ; le code doit échouer avec un message clair s'il est absent.

## Langues

Code, commentaires, tests, messages de commit : **anglais**. Contenu produit (conseils, UI,
vocabulaire du domaine : plantes, arrosage, rempotage) : **français**.

## Tests

- Les clients API HA se testent sur des fixtures des réponses réelles (structure et `entity_id`
  réels, valeurs représentatives et non personnelles — protocole dans `SPEC.md`).
- Zéro réseau dans les tests unitaires.

## Conventions

- Commits conventionnels (`feat:`, `fix:`, `docs:`), PR courtes et ciblées sur `main`.
- Suivi courant : projet GitHub « AgentJardinier », jalons M0-M6 décrits dans `ROADMAP.md`.
- Aucun secret dans le repo : tokens HA, adresse locale de l'instance, données personnelles des
  capteurs.
- Les docs produit (`PRD.md`, `ROADMAP.md`) ne se modifient que sur décision explicite d'Arnaud.

## Agent skills

### Issue tracker

GitHub Issues de ce repo via `gh` CLI — jalons M0-M6 et projet « AgentJardinier » déjà en place. See `docs/agents/issue-tracker.md`.

### Triage labels

Les 5 rôles canoniques de triage, label = nom du rôle. See `docs/agents/triage-labels.md`.

### Domain docs

single-context : `CONTEXT.md` + `docs/adr/` à la racine. See `docs/agents/domain.md`.
