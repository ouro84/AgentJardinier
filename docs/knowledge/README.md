# docs/knowledge/ — Connaissance de domaine

Données horticoles **révisables** : matière première de l'**Inventaire** YAML (ADR 0007) et, en
M2b, du calendrier saisonnier des règles (PRD F11). Le doc principal :
`entretien-plantes-interieures.md`.

## Règle d'enrichissement (mécanique actée sur l'issue #9, grilling du 2026-11-18)

Objectif : une espèce ajoutée à l'Inventaire est toujours documentée ici, **sans geste d'Arnaud** —
ni recherche, ni relecture de PR.

1. **Marqueur d'explicitation** — une plante dont l'`espece` n'a pas de fiche dans le doc porte
   `a_documenter: true` dans `config/inventory.yaml`.
2. **Test de couverture** — le test de couverture du repo compare les espèces de l'Inventaire aux
   fiches du doc et **échoue** si une espèce est hors knowledge sans son marqueur ; son message
   liste les gaps et l'instruction. Le boot n'en dépend jamais : l'Inventaire est autoporteur
   (ADR 0007, verdict #9 — validation structurelle seulement).
3. **Enrichissement par l'agent, commit direct** — toute session qui voit un gap (marqueur,
   test rouge, ajout de plante) rédige la fiche manquante **selon la méthode du doc** (sources
   primaires ou de référence citées ; plages avec divergences notées en § 1.3 ; zones fragiles
   marquées en § 3.2) et la commite **directement sur main** (`docs:`), **sans PR** — décision
   explicite d'Arnaud : la convention « PR courtes » est écartée pour ce seul chemin. La même
   session met à jour l'entrée d'Inventaire (seuils sourcés, marqueur retiré) ; le test repasse
   au vert.

Pour une nouvelle espèce : ajouter la ligne au tableau récapitulatif § 1.1 + la fiche § 1.2 au
format des fiches existantes ; compléter groupes (§ 3), divergences (§ 1.3), zones fragiles
(§ 3.2) et sources (§ 4) si pertinent.
