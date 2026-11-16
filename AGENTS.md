# AGENTS.md

Instructions pour tout agent de code (OpenCode, Claude, Hermes) travaillant dans ce repo.

## Le projet

PoC d'un agent IA d'accompagnement au jardinage : plantes d'intérieur d'abord, extérieures ensuite.
L'agent lit les données des capteurs déjà présents à domicile via l'API Home Assistant (HA) et les
traduit en conseils d'entretien (arrosage, lumière, rempotage…).

La **boucle** — capteurs HA → analyse → conseil — est le cœur du PoC : chaque contribution fait
avancer la boucle ou l'affermir. Le plus simple qui prouve la boucle l'emporte toujours sur
l'architecture préparée pour plus tard. Toute fonctionnalité plantes d'extérieur se refuse tant que
la boucle intérieure n'est pas prouvée.

## Home Assistant — la source de données

- Les données viennent de l'API REST/WebSocket de l'instance HA d'Arnaud. Ne jamais inventer un
  `entity_id`, une unité ou un état : mesurer d'abord (appel API réel), puis enregistrer la
  découverte dans `SPEC.md` avec la fixture correspondante.
- Le PoC est **lecture seule** sur HA : ne jamais appeler un service ni écrire un état sans accord
  explicite d'Arnaud.
- Le token d'accès HA est un secret : jamais en dur, jamais en log, jamais en test. Il vit dans
  `.env` (gitignoré) ; le code doit échouer avec un message clair s'il est absent.

## Langues

Code, commentaires, tests, messages de commit : **anglais**. Contenu produit (conseils, UI,
vocabulaire du domaine : plantes, arrosage, rempotage) : **français**.

## Tests

- Les clients API HA se testent sur des fixtures des réponses réelles, enregistrées au fil des
  découvertes.
- Zéro réseau dans les tests unitaires.

## Conventions

- Commits conventionnels (`feat:`, `fix:`, `docs:`), PR courtes et ciblées sur `main`.
- Aucun secret dans le repo : tokens HA, adresse locale de l'instance, données personnelles des
  capteurs.
- Les docs produit (`PRD.md`, `ROADMAP.md`) ne se modifient que sur décision explicite d'Arnaud.
