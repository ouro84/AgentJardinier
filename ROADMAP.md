# ROADMAP.md

Principe : la boucle d'abord (voir `AGENTS.md`). Chaque jalon livre un morceau de boucle
**prouvable** — un jalon est fermé quand son verdict est constaté, pas quand son code est écrit.
Le suivi courant vit sur le projet GitHub « AgentJardinier », jalons GitHub = M0, M1, M2a, M2b,
M3-M5. Le produit — vision, critère de succès, parcours, features — vit dans `PRD.md` (acté en
session de cadrage du 17/11/2026).

## M0 — Découverte

Mesurer les entités réelles et enregistrer les découvertes dans `SPEC.md` avec fixtures anonymisées.
Aucun code métier.

**Verdict** : `SPEC.md` complet (Sources Airzone, météo, caméras) + fixtures dans le repo.

## M1 — Boucle dégradée (lecture)

Bootstrap du service : uv + FastAPI + settings stricts (échec clair sans `HA_BASE_URL`/`HA_TOKEN`) +
Dockerfile slim + compose KNAS (ADR 0003). Client HA REST testé respx sur les fixtures M0 (ADR 0005).
Règles calculant les États climatiques (ADR 0002). SQLite : snapshots de polling + Déclarations
(arrosage, rempotage). Endpoint `POST /declarations` authentifié bearer.

**Verdict** : depuis le container sur le KNAS, les États se calculent sur données réelles en continu.

## M2a — Conseil & canal (à la demande)

Inventaire YAML (ADR 0007). Interface LLM isolée : primaire OpenRouter free, repli plateforme z.ai
(ADR 0006). Génération de Conseil : États + Inventaire + historique → texte français (ADR 0002).
Serveur MCP exposant `get_states`, `get_advice`, `declare_care` (générique, type en paramètre),
`get_history`, `get_alerts`. Toolset Hermes à la demande (ADR 0004). Arnaud demande → l'agent
répond ; l'agent n'initie pas encore.

**Verdict** : un Conseil pertinent en français est reçu dans Hermes quand Arnaud le demande.

## M2b — L'agent prend l'initiative

Hermes consomme : job planifié de récap hebdomadaire + polling des alertes (État hors zone ou
entretien en retard → message) + guidance saisonnière — calendrier en data (espèce × fenêtres
rempotage/taille/bouturage/engrais, issu de `docs/knowledge/`), nudges dans le récap et
Sollicitation dédiée à l'ouverture d'une fenêtre (ADR 0004, ADR 0002). Répétition générale du critère de proactivité
(PRD § 3, S3).

**Verdict** : sur une semaine de service continu, récap actionnable reçu + au moins une guidance
saisonnière pertinente + alertes arrivées sans sollicitation d'Arnaud.

## M3 — UI & auth

Skeleton UI Next.js *static export* servi par FastAPI (ADR 0003), design pass impeccable, auth
PIN/bearer derrière tailnet. Écrans (sketchs dans `docs/design/ecrans.md`) : Inventaire (liste +
formulaire, écriture du YAML en volume), fiche plante (identité, historique, badge d'État en
lecture seule, déclaration express), observatoire « Boucle » en lecture seule.

**Verdict** : Inventaire géré et Boucle observable depuis l'app derrière tailnet, design validé.

## M4 — Source image

Caméra Netatmo du salon (`camera.kamera_salon`, déjà mesurée) comme Source image : frame lue via
`camera_proxy` à chaque cycle, traitée en mémoire sur la zone des plantes, puis jetée. Seul le
Relevé lumière est historisé (sombre / naturelle / artificielle, luminance relative), lisible dans
l'observatoire et via `get_history`. Prototype de préremplissage de l'Inventaire par analyse
d'une photo envoyée depuis le formulaire (vision LLM → formulaire prérempli → relecture) —
expérimental, non requis par le critère de succès. **Mémoire sourcée de l'agent** (vision
« agent expert », 29/11/2026) : connaissance par espèce en base versionnée, amorcée par les 25
fiches de `docs/knowledge/` (#21), enrichie par Hermes pour toute espèce inconnue (#65).

**Verdict** : 7 jours de Relevés lumière horaires continus sur données réelles, sans casser M1-M3.

## M5 — Évaluation

Journal de pertinence : chaque sollicitation (récap, alerte, dialogue) est notée pertinent/non, sur
**3 mois de service continu**. Cas multi-facteurs documenté (le delta qu'aucune règle HA ne capture).
Verdict final du PoC.

**Verdict** : décision produit actée — go (nouveau ROADMAP produit) ou no-go (lessons learned).

## Post-PoC (potentiel, non planifié)

Dialogue expert avec photo (question, diagnostic, réponse appuyée sur l'historique de la plante —
PRD P10) · plantes d'extérieur · capteurs sol BLE + proxy ESP32 · téléphone en caméra IP (#19) ·
publication des Conseils dans HA (écriture — accord explicite
requis) · dashboard HA · ouverture au foyer · UI sur Vercel · API plantes externe (Perenual).
