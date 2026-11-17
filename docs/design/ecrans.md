# Sketchs écrans — AgentJardinier

Sketchs de **structure et de contenu** uniquement : le design system et les maquettes visuelles
viendront dans une session dédiée. Contraintes actées : mobile-first (accès tailnet depuis le
téléphone), libellés français au vocabulaire du glossaire (État, Conseil, Inventaire,
Sollicitation), l'UI **reflète et saisit mais ne pousse pas** — le seul canal de poussé est Hermes.

Chaque écran sert au moins un pas de parcours (règle de coupe de la PRD, § 5).

## Couverture des 9 parcours

La table est la réponse à la question « 6 écrans suffisent-ils ? » : oui, parce que trois
parcours vivent **entièrement dans Hermes** (P4, P5 et la partie poussée de P1/P3) — c'est la
stance « l'agent pilote ». Le calage a révélé un trou : **P9 n'avait aucun écran** ; E7 est
proposé pour le combler (à valider).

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
| P9 évaluer | à caler | **E7 (proposé)** |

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

## E7 — Journal de pertinence (proposé — à valider)

Rôle : P9 (évaluer). **Écran proposé à l'issue du calage parcours × écrans** — P9 n'était couvert
par aucun écran. La question produit associée : la notation passe-t-elle par cette UI, par Hermes
(« pertinent » / « non » en réponse), ou par les deux ? Tranché au plus tard en M5 ; ce sketch
assume l'option UI pour donner une base de discussion.

```
+----------------------------+
| Journal (3 mois)           |
+----------------------------+
| 16/11 recap hebdo          |
|   [pertinent] [non]        |
| 15/11 alerte air sec       |
|   [pertinent] [non]        |
| 13/11 question "ca va ?"   |
|   [pertinent] [non]        |
+----------------------------+
| Pertinent : 92 %           |
| Danger : 0                 |
| Proactif ce mois : 5       |
+----------------------------+
```

Contenu : Sollicitations récentes avec notation un-tap, stats du critère de succès (S1
pertinence, S2 danger, S3 proactivité). La notation depuis Hermes resterait utile « à chaud » —
c'est précisément l'arbitrage à trancher.

## Suite

Le design system (session dédiée) partira de ces sketchs : palette, typo, composants (badge,
carte plante, modal de Déclaration), et décisions ouvertes ci-dessus à trancher sur maquettes.
