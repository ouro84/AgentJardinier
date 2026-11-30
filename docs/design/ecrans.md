# Sketchs écrans — AgentJardinier

Sketchs de **structure et de contenu** uniquement : le design system et les maquettes visuelles
viendront dans une session dédiée. Contraintes actées : mobile-first (accès tailnet depuis le
téléphone), libellés français au vocabulaire du glossaire (État, Conseil, Inventaire,
Sollicitation), l'UI **reflète et saisit mais ne pousse pas** — le seul canal de poussé est Hermes.

Chaque écran sert au moins un pas de parcours (règle de coupe de la PRD, § 5).

## Couverture des 9 parcours

La table est la réponse à la question « 6 écrans suffisent-ils ? » : oui, parce que trois
parcours vivent **entièrement dans Hermes** (P4, P5 et la partie poussée de P1/P3) — c'est la
stance « l'agent pilote ». Le calage a révélé un trou : **P9 n'avait aucun écran** ; E7 le
comble (construit en M3, validé au grilling #22 du 30/11/2026).

| Parcours | Canal principal | Écran(s) |
|---|---|---|
| P1 passage quotidien | Hermes | E6 (coup d'œil, optionnel) |
| P2 déclarer un entretien | Hermes + UI | E3 + E5 |
| P3 alerte | Hermes (poussé) | badge sur E3 / E6 |
| P4 récap hebdomadaire | Hermes (poussé) | — (aucun écran, par design) |
| P5 guidance saisonnière | Hermes (poussé) | — (aucun écran, par design) |
| P6 gérer l'Inventaire | UI | E2 + E4 |
| P7 fiche d'identité | UI | E3 |
| P8 préremplissage photo | UI (M4) | E4 prérempli |
| P9 évaluer | Hermes + UI | **E7** |

## E1 — Authentification (PIN)

Rôle : protéger l'app derrière tailnet (parcours : tous les écrans). Un seul écran, pas de
comptes : Arnaud seul au PoC.

```
+----------------------------+
|  AgentJardinier            |
|                            |
|  Code PIN                  |
|  [ * ] [ * ] [   ] [   ]   |
|                            |
|  [ 1 2 3 ]                 |
|  [ 4 5 6 ]                 |
|  [ 7 8 9 ]                 |
|  [   0 <- ]                |
|                            |
|  Acces protege · tailnet   |
+----------------------------+
```

Décisions : PIN → token bearer mémorisé (re-prompt seulement après expiration) ; échec → message
neutre, pas de compteur bloquant au PoC.

## E2 — Inventaire (liste)

Rôle : P6 (gérer l'Inventaire). Point d'entrée de l'app.

```
+----------------------------+
| Inventaire           [ + ] |
| 12 plantes · 2 en alerte   |
+----------------------------+
| Monstera                   |
|   Salon · air sec !        |
| Pothos                     |
|   Bureau · ok              |
| Calathea                   |
|   Salon · froid !          |
| ...                        |
+----------------------------+
| [Inventaire] [Boucle]      |
+----------------------------+
```

Contenu d'une ligne : nom d'usage, pièce, badge d'État (ok / État hors zone avec le mot du
glossaire : « air sec », « froid », « sombre »…). Compteur d'en-tête : N plantes, M en alerte.
Tri proposé : plantes en alerte d'abord. Appui sur une ligne → E3. « + » → E4. Onglet « Boucle »
→ E6.

Décisions ouvertes : une photo miniature par plante (utile, mais dépend de M4) — à caler au
design pass.

## E3 — Fiche plante

Rôle : P7 (fiche d'identité), P2 (déclarer), P3 (badge). Le centre de consultation.

```
+----------------------------+
| <- Monstera deliciosa      |
| Salon · pot 24 cm          |
| Etat : air sec !           |
+----------------------------+
| [Arrose]  [Rempote]        |
| [Taille]  [Bouture]        |
| [Engrais]                  |
+----------------------------+
| Exigences (Inventaire)     |
| T° 18-27 · humid. > 50 %   |
| lumiere moyenne            |
+----------------------------+
| Historique                 |
| 14/11 arrosage             |
| 02/11 engrais              |
| 28/10 Conseil : rapprocher |
| de la fenetre              |
| ...                        |
+----------------------------+
| [Modifier]                 |
+----------------------------+
```

Contenu : identité (espèce, pièce, pot), État courant, **actions rapides** (E5), exigences
telles qu'écrites dans l'Inventaire, historique fusionné Déclarations + Conseils (anti-
chronologique). Badge en lecture seule : il reflète, Hermes pousse.

Décisions ouvertes : la photo de la plante en en-tête (M4) ; combien de Conseils dans
l'historique avant pagination.

## E4 — Formulaire plante (ajout / édition)

Rôle : P6 (ajouter, éditer), P8 (préremplissage photo M4).

```
+----------------------------+
| <- Nouvelle plante         |
| [ Photo -> pre-remplir ]   |  <- M4, experimental
| Nom d'usage _____________  |
| Espece (autocompletion) _  |
| Piece  [ Salon      v ]    |
| Pot cm [ 24         v ]    |
| T° seuils [ 18 ] - [ 27 ]  |
| Humid. seuil min [ 50 ] %  |
| Lumiere [ moyenne   v ]    |
|                            |
|      [Annuler]  [OK]       |
+----------------------------+
```

Les seuils par défaut viennent de la connaissance de domaine (`docs/knowledge/`) via
l'autocomplétion d'espèce — pré-remplis, modifiables : ce sont des données révisables par
Arnaud. Écriture → YAML de l'Inventaire en volume.

Décisions ouvertes : l'autocomplétion d'espèce liste quoi (la connaissance de domaine + espèces
déjà saisies) ; champs avancés (date d'achat, substrat) — hors PoC sauf besoin prouvé.

## E5 — Déclaration express (modal, pas une page)

Rôle : P2. Le geste « je suis devant la plante » : un appui, une confirmation, c'est historisé.

```
 (modal ouverte depuis E3, apres appui sur [Arrose])
+----------------------------+
| Arrosage — Monstera        |
| Quand : maintenant  [v]    |
| Note (option) __________   |
|                            |
|      [Annuler]  [ OK ]     |
+----------------------------+
```

Cinq boutons sur la fiche = les cinq types de Déclaration (arrosage, rempotage, taille,
bouturage, engrais). Chacun ouvre ce même modal. → `POST /declarations`.

Décisions : « maintenant » par défaut (le geste est dans l'instant) ; option « hier soir » pour
l'oubli du jour.

## E6 — Observatoire « Boucle »

Rôle : P1 (coup d'œil), P3 (vue d'ensemble des alertes). La vue du fonctionnement, lecture seule.

```
+----------------------------+
| Boucle         [Invent.]   |
+----------------------------+
| Sources                    |
| Airzone ok · MET ok        |
| Dernier polling : 12 min   |
+----------------------------+
| Etats                      |
| Monstera  air sec !        |
| Pothos    ok               |
| Calathea  froid !          |
+----------------------------+
| Activite recente           |
| 16/11 recap hebdo (push)   |
| 15/11 arrosage Monstera    |
| 15/11 alerte air sec       |
+----------------------------+
```

Trois sections : Sources vives (dernier polling = la Boucle tourne), États par plante (→ E3),
activité récente fusionnant Déclarations et Sollicitations (→ utile à P9 pour retrouver ce
qu'Hermes a poussé, et ce qu'Arnaud a fait).

Décisions ouvertes : afficher le cycle complet de la Boucle (règles évaluées, LLM sollicité) ou
rester au niveau « sources → états → conseils » ; à caler au design pass.

## E7 — Journal de pertinence

Rôle : P9 (évaluer). Écran proposé au calage parcours × écrans, construit en M3, étendu en M5
(grilling #22, ADR 0010). La notation passe par **les deux canaux** : à chaud dans Hermes (Arnaud
répond au message, la référence `réf. S…` / `réf. C…` désigne l'item), à froid ici pour noter,
rattraper et relire.

```
+----------------------------+
| Journal de pertinence      |
| Jour 23/90 · couverture 86%|
+----------------------------+
| S1 pertinent : 92 %        |
| S2 dangereux : 0           |
| S3 ce mois : 3             |
| S4 cas confirmés : 0 (2 ?) |
+----------------------------+
| À noter (4)                |
| 16/11 récap hebdo   S412   |
|   [pertinent] [non] [!]    |
| 15/11 alerte air sec S409  |
|   [pertinent] [non] [!]    |
| 13/11 Conseil demandé C87  |
|   [pertinent] [non] [!]    |
+----------------------------+
| Candidats multi-facteur    |
| C85 Grand Pothos           |
|   climat + entretien       |
|   [confirmer : pourquoi ?] |
+----------------------------+
```

Contenu : Sollicitations poussées et Conseils demandés avec leur référence, notation un-tap à
trois niveaux (« ! » = dangereux, motif obligatoire), items dangereux en tête, items non notés
signalés « à noter ». En tête, les stats de la Période d'évaluation : S1 avec sa couverture
(valide à partir de 80 %), S2, S3 du mois, S4. Une section liste les candidats multi-facteur
(au moins deux familles de facteurs sur une plante) ; Arnaud en confirme un avec une phrase.

## Suite

Le design system (session dédiée) partira de ces sketchs : palette, typo, composants (badge,
carte plante, modal de Déclaration), et décisions ouvertes ci-dessus à trancher sur maquettes.
