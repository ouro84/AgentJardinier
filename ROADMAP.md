# ROADMAP.md

Principe : la boucle d'abord (voir `AGENTS.md`). Chaque jalon livre un morceau de boucle
**prouvable** — un jalon est fermé quand son verdict est constaté, pas quand son code est écrit.
Le suivi courant vit sur le projet GitHub « AgentJardinier », jalons GitHub = M0-M5.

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

## M2 — Conseil & canal

Inventaire YAML (ADR 0007). Interface LLM isolée : primaire OpenRouter free, repli plateforme z.ai
(ADR 0006). Génération de Conseil : États + Inventaire + historique → texte français (ADR 0002).
Serveur MCP exposant `get_states`, `get_advice`, `declare_watering`, `get_history`, `get_alerts`.
Hermes consomme : job planifié de récap hebdomadaire + polling des alertes (État hors zone → message)
(ADR 0004).

**Verdict** : un Conseil pertinent en français est reçu dans la conversation Hermes, hebdo + alertes.

## M3 — UI & auth

Skeleton UI Next.js *static export* servi par FastAPI (ADR 0003), design pass impeccable, gestion de
l'Inventaire (liste + formulaire, écriture du YAML en volume), auth PIN/bearer derrière tailnet.

**Verdict** : Inventaire géré depuis l'app derrière tailnet, design validé.

## M4 — Source image

Téléphone en caméra IP (app type IP Webcam) + intégration generic camera dans HA — **geste d'Arnaud**,
documenté par un guide dans le repo. Lecture de la frame via `camera_proxy` comme nouvelle Source.
Prototype de préremplissage de l'Inventaire par analyse photo (vision LLM → formulaire prérempli) —
expérimental, non requis par le critère de succès.

**Verdict** : l'image entre dans la boucle sans casser M1-M2.

## M5 — Évaluation

Journal de pertinence : chaque sollicitation (récap, alerte, dialogue) est notée pertinent/non, sur
**3 mois de service continu**. Cas multi-facteurs documenté (le delta qu'aucune règle HA ne capture).
Verdict final du PoC.

**Verdict** : décision produit actée — go (nouveau ROADMAP produit) ou no-go (lessons learned).

## Post-PoC (potentiel, non planifié)

Capteurs sol BLE + proxy ESP32 · publication des Conseils dans HA (écriture — accord explicite
requis) · dashboard HA · ouverture au foyer · UI sur Vercel · API plantes externe (Perenual).
