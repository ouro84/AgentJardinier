# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js *static export* servi par FastAPI dans le container unique (ADR 0003, ROADMAP M3) — acté
en session de cadrage du 17/11/2026. Le backend (FastAPI, uv, SQLite, ADRs 0001-0007) existe ; le
code UI n'est pas encore commencé au moment de l'init.

## Users

Arnaud, unique utilisateur du PoC (l'ouverture au foyer est un post-PoC explicite). Situation :
devant ses plantes avec le téléphone (accès tailnet, geste « déclaration express ») ou ailleurs
via Hermes (WhatsApp/Telegram). Job : se faire piloter l'entretien du jardin intérieur pendant
qu'il suit, déclare et corrige — pas tenir un cahier de quart.

## Product Purpose

Agent qui pilote l'entretien des plantes d'intérieur : il lit les Sources domotiques Home
Assistant (climat par pièce Airzone, météo, caméras Netatmo), calcule les États par règles
déterministes, formule des Conseils en français (LLM borné à la formulation), pousse des
Sollicitations sur Hermes (récap hebdomadaire, alertes, guidance saisonnière) et tient la mémoire
des plantes (Inventaire YAML + historique des Déclarations et Conseils). La Boucle — Sources →
analyse → Conseil — est le cœur du produit. Succès du PoC : critères S1-S4 sur 3 mois de service
continu (PRD § 3), verdict go/no-go en M5.

## Positioning

La Boucle en Mode dégradé (ADR 0001) : aucune mesure dédiée plante — l'environnement (climat par
pièce × météo) et les Déclarations d'Arnaud remplacent le capteur de sol. Les règles
déterministes décident, le LLM ne fait que formuler (ADR 0002), le tout branché sur les données
domotique réelles du foyer et sur un canal de messagerie existant (Hermes). Un produit voisin ne
peut pas copier « l'agent qui pilote » sans cette boucle et cette stance.

## Operating Context

- Canal produit : **Hermes** (WhatsApp/Telegram) — seul canal de poussé ; l'agent y initie la
  majorité des Sollicitations.
- UI locale : derrière tailnet, depuis le téléphone en priorité (mobile-first acté dans
  `docs/design/ecrans.md`), auth PIN/bearer.
- Container unique Python sur le NAS (KNAS, ADR 0003) ; l'UI est un *static export* servi par
  FastAPI.
- Contenu produit en français, au vocabulaire du glossaire `CONTEXT.md` (fait loi) : Boucle,
  Source, Déclaration, État d'une plante, Conseil, Inventaire, Sollicitation, Mode dégradé.
- Home Assistant en lecture seule stricte (ADR 0005) ; aucune écriture HA sans accord explicite.
- Connaissance de domaine (exigences par espèce, calendrier saisonnier) : données révisables dans
  `docs/knowledge/`, jamais de logique codée en dur.

## Capabilities and Constraints

- Périmètre UI M3 (sketchs E1-E7 dans `docs/design/ecrans.md`, actés structure et contenu) :
  authentification PIN (E1), Inventaire liste (E2), fiche plante (E3) avec déclaration express
  (E5, modal), formulaire plante (E4, écriture du YAML en volume, autocomplétion d'espèce),
  observatoire « Boucle » lecture seule (E6), journal de pertinence (E7, **inclus dans la passe
  design comme proposition** — décision d'Arnaud du 20/11/2026).
- Les badges d'alerte de l'UI sont en lecture seule : l'UI reflète et saisit, **ne pousse jamais**
  — Hermes est le seul canal d'initiative.
- Non-goals UI du PoC : écran de réglages, encyclopédie des espèces, métriques agrégées de santé
  ou de croissance (non mesurables en Mode dégradé).
- Décisions explicitement ouvertes (à trancher pendant ou après la passe design) : canal de
  notation P9 (Hermes / UI / les deux — au plus tard M5) ; miniatures photo par plante (dépend de
  M4) ; profondeur de l'observatoire (cycle complet de la Boucle vs sources → États → conseils) ;
  tendance des États et vue calendrier d'entretien comme candidats du design pass.

## Brand Commitments

- Nom : **AgentJardinier**.
- Voix : français, Conseils actionnables et datés, vocabulaire du glossaire (un terme nouveau
  plutôt qu'un synonyme flou).
- Stance actée : « l'agent pilote, Arnaud suit et déclare » ; l'UI reflète et saisit, ne pousse
  pas.
- Aucun asset visuel, logo ou référence esthétique n'est acté à ce jour.

## Evidence on Hand

- Sketchs E1-E7 (structure + contenu, avec décisions ouvertes par écran) : `docs/design/ecrans.md`.
- PRD actée (vision, 9 parcours P1-P9, features F1-F20, critères S1-S4) : `PRD.md`.
- ROADMAP M0-M5 avec verdicts par jalon : `ROADMAP.md` — M1, M2a, M2b livrés ; M3 (UI & auth)
  démarre par la passe design.
- Glossaire : `CONTEXT.md`. Entités HA mesurées + fixtures : `SPEC.md` et `tests/fixtures/`.
- Connaissance de domaine : `docs/knowledge/entretien-plantes-interieures.md`.
- Absences à ne pas fabriquer : pas de photo des plantes réelles (passage photo prévu M4), pas de
  liste complète d'espèces réelles, pas de logo ni d'asset de marque, pas de design system
  existant — la passe design M3 part des sketchs, pas d'un monde visuel en place.

## Product Principles

1. **L'agent pilote, Arnaud suit et déclare** — la consultation et la saisie existent pour
   soutenir la prise en main, pas pour la remplacer.
2. **La Boucle d'abord** — chaque écran sert au moins un pas de parcours ; rien qui ne fasse pas
   avancer ou affermir la Boucle.
3. **Le Mode dégradé s'assume** — l'UI reflète ce que les Sources et les Déclarations disent,
   n'invente aucune mesure qu'on n'a pas.
4. **L'UI reflète et saisit, ne pousse pas** — Hermes est le seul canal d'initiative ; les badges
   restent des états, pas des notifications.
5. **Données révisables, pas de logique figée** — seuils, exigences et calendriers sont des
   données qu'Arnaud édite depuis l'UI (YAML de l'Inventaire).
