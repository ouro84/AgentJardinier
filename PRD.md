# PRD.md — AgentJardinier (PoC)

**Un agent qui pilote l'entretien du jardin intérieur d'Arnaud** : il lit les Sources domotiques
(Home Assistant), pousse des conseils d'entretien en français sur Hermes, et tient la mémoire des
plantes — pendant qu'Arnaud suit et déclare.

Ce document porte le **quoi** et le **pourquoi** produit. Le **comment** technique vit dans
`docs/adr/` (les ADRs font loi), le **quand** dans `ROADMAP.md`, le vocabulaire dans `CONTEXT.md`
(le glossaire fait loi : Boucle, Source, Déclaration, État d'une plante, Conseil, Inventaire,
Sollicitation, Mode dégradé, Pièce extérieure, Zone). Décisions actées en session de cadrage du 17/11/2026 ; vision
« agent expert » amendée par Arnaud le 29/11/2026 (grilling #21).

## 1. Vision

**Principe directeur n°1 — l'agent pilote, Arnaud suit et déclare.**

AgentJardinier n'est pas un cahier de quart où l'on consigne ses actions : c'est un jardinier de
poche qui prend l'initiative. Il pousse les Sollicitations (récap hebdomadaire, alertes, guidance
saisonnière), il dit « c'est la saison pour bouturer ton Ficus », et il accompagne l'entretien
**et le développement** du jardin — arroser, rempoter, tailler, fertiliser, mais aussi multiplier
par bouturage. La consultation et la saisie existent pour soutenir cette prise en main, pas pour
la remplacer.

**Principe directeur n°2 — un agent expert de son domaine (29/11/2026).**

L'agent tourne 24/7 et prodigue ses conseils sur toutes les plantes d'Arnaud — intérieures
d'abord, extérieures ensuite. Ajouter une plante se fait par **une simple photo** : l'agent
reconnaît l'espèce et réunit lui-même, en expert, toutes les caractéristiques nécessaires à ses
soins, **sourcées** (références horticoles citées, jamais sa seule mémoire de modèle). Il en tient
la **mémoire** et s'en sert pour dire quand et comment arroser (calendrier), quand rempoter,
bouturer, tailler, fertiliser. Arnaud peut enfin **discuter** avec lui (Hermes ou chatbot) quand
il a une question — maladie, aspect inquiétant, photo de l'état de la plante jointe — et la
réponse s'appuie sur tout ce que l'agent connaît de la plante : son espèce, son historique, les
soins déjà apportés.

Un seul utilisateur au PoC : **Arnaud**. L'ouverture au foyer est un post-PoC explicite.

## 2. Problème

Les plantes d'intérieur n'ont pas de capteur dédié — c'est le Mode dégradé (ADR 0001) :
l'environnement est visible (climat par pièce, météo, images), les plantes ne sont pas mesurées.
Conséquences aujourd'hui : arrosage au feeling, saisonnalité ignorée (rempotages et bouturages
manqués), aucune mémoire des exigences par espèce, aucun historique d'entretien.

La réponse du PoC est la **Boucle** : Sources HA → analyse (règles déterministes, LLM borné à la
formulation) → Conseil (ADR 0002).

## 3. Objectif du PoC & critère de succès

Prouver la Boucle en mode dégradé sur **3 mois de service continu** (M5) :

| # | Critère | Seuil |
|---|---|---|
| S1 | Sollicitations jugées pertinentes par Arnaud | ≥ 90 % |
| S2 | Conseils dangereux | 0 |
| S3 | Conseils proactifs et actionnables poussés par l'agent | ≥ 1 par mois — le récap hebdo compte dès qu'il porte un vrai Conseil actionnable |
| S4 | Cas multi-facteur documenté (le delta qu'aucune règle HA ne capture) | ≥ 1 |

Le verdict final (go → nouveau ROADMAP produit / no-go → lessons learned) se prend sur ces quatre
critères, pas sur la qualité technique.

## 4. Périmètre

### Dans le PoC

- Plantes d'intérieur, en Mode dégradé : Sources actées = climat par pièce (Airzone), météo
  (met.no), caméra Netatmo du salon — Relevé lumière en M4 (le téléphone-caméra passe post-PoC).
- **Mémoire sourcée de l'agent** (connaissance par espèce) : base versionnée qui préremplit
  l'Inventaire depuis une photo (M4, #21) et s'enrichit par Hermes pour une espèce inconnue
  (M4, #65).
- Canal produit : **Hermes** (WhatsApp/Telegram) — consultation à la demande, Déclarations, récap
  hebdomadaire, alertes, guidance saisonnière. **Seul canal de poussé.**
- UI locale derrière tailnet (auth PIN) : Inventaire, fiche plante, observatoire « Boucle »,
  déclaration express. L'UI reflète et saisit ; elle ne pousse pas.
- Journal de pertinence et verdict (M5).
- **Plantes d'extérieur** (M6, #123, décision d'Arnaud du 08/12/2026) : Pièces extérieures et Zones,
  météo et prévisions (gel, pluie, vent, orage), rentrée et sortie des plantes en pot. Déployées
  dès qu'elles sont prêtes, donc comptées dans l'évaluation.

### Non-goals du PoC

- Capteur physique dédié plante (le futur « capteur » du glossaire).
- Ouverture au foyer, multi-utilisateurs.
- Push natif HA (notifications Companion, persistent notifications). **Critère de réouverture** :
  si des Sollicitations se perdent ou traînent de façon répétée pendant M2b/M5, activer le canal
  HA — geste Companion d'Arnaud + amendement ADR 0005 + nouvelle ADR.
- Toute écriture dans HA au-delà de la lecture (ADR 0005) : chaque exception exigera un accord
  explicite d'Arnaud.
- Design system et maquettes visuelles : session dédiée ultérieure, sur la base des sketchs.
- Vue « encyclopédie » des espèces dans l'UI : la connaissance de domaine reste une donnée
  interne ; elle émerge via l'autocomplétion du formulaire (F13) et les fiches plante (F14).
- Écran de réglages : la configuration vit dans l'environnement et les données YAML, pas dans
  l'app.
- Métriques agrégées de « santé » ou de croissance des plantes : non mesurables en Mode dégradé
  (pas de capteur plante) ; une simple tendance des États reste un candidat pour le design pass
  (§ 8).
- Post-PoC (`ROADMAP.md`) : capteurs sol BLE, publication des Conseils dans HA, dashboard HA,
  UI sur Vercel, API Perenual.

## 5. Parcours utilisateurs

Dix parcours. Règle de coupe : **chaque feature sert au moins un parcours ; chaque écran sert au
moins un pas de parcours.** Un parcours sans écran est normal : le produit vit d'abord dans Hermes.

| # | Parcours | Canal | Déclencheur | Écran(s) |
|---|---|---|---|---|
| P1 | Le passage quotidien | Hermes (coup d'œil Observatoire possible) | Arnaud, chaque jour | E6 optionnel |
| P2 | Déclarer un entretien | Hermes ou UI, devant la plante | une action réelle | E3 + E5 |
| P3 | L'alerte | Hermes (poussé) | État hors zone | badge sur E3/E6 |
| P4 | Le récap hebdomadaire | Hermes (poussé) | job planifié | — |
| P5 | La guidance saisonnière | Hermes (poussé) | fenêtre saisonnière × espèce | — |
| P6 | Gérer l'Inventaire | UI | plante nouvelle ou changement | E2 + E4 |
| P7 | La fiche d'identité | UI | « c'est quoi déjà cette plante ? » | E3 |
| P8 | Le préremplissage photo | UI (expérimental, M4) | plante nouvelle | E4 prérempli |
| P9 | Évaluer | Hermes (réponse au message) + UI | chaque Sollicitation ou Conseil reçu | E7 |
| P10 | Le dialogue expert (avec photo) | Hermes ou chatbot (cible, non planifié) | une question d'Arnaud | — |

**P1 — Le passage quotidien.** Arnaud ouvre WhatsApp : « ça va, les plantes ? » → Hermes appelle
`get_states`/`get_advice` → réponse courte, plante par plante, avec l'action qui compte.
Variante : coup d'œil à l'observatoire pour voir les États et les Sources d'un seul regard.

**P2 — Déclarer un entretien.** Arnaud vient d'arroser (ou rempoter, tailler, bouturer,
fertiliser). Devant la plante : bouton sur la fiche (E5). Ailleurs : message Hermes (« j'ai arrosé
le pothos ») → `declare_care` → confirmation et historisation. La Déclaration nourrit la Boucle
comme une mesure.

**P3 — L'alerte.** Les règles détectent un État hors zone (air sec, froid…). Polling horaire →
message Hermes sur la plante concernée et quoi faire → Arnaud agit → il déclare (P2). Dans l'UI,
l'alerte est un badge en lecture seule sur la fiche et l'observatoire — jamais une notification.

**P4 — Le récap hebdomadaire.** Le job planifié agrège la semaine : États, Conseil actionnable,
rappels. Un message qui se lit en une minute et se termine par une action.

**P5 — La guidance saisonnière.** Le calendrier (data, par espèce) ouvre une fenêtre — rempotage
au printemps, bouturage en croissance, fertilisation en végétation → nudge ciblé dans le récap ou
Sollicitation dédiée : « c'est le moment de rempoter ton Ficus ». Arnaud suit, puis déclare (P2).

**P6 — Gérer l'Inventaire.** Nouvelle plante : liste → formulaire → le YAML est écrit en volume ;
la Boucle la voit au cycle suivant. Édition des exigences (seuils) quand la connaissance évolue.

**P7 — La fiche d'identité.** « C'était quoi déjà mon Calathea ? » → la fiche : identité (espèce,
pot, pièce), exigences, État courant, historique d'entretien et de Conseils, actions rapides.

**P8 — Le préremplissage photo (expérimental, M4).** Photo de la plante prise depuis le formulaire
→ analyse vision LLM : jusqu'à trois espèces candidates → la mémoire sourcée de l'agent fournit
tous les champs (exigences comprises) → Arnaud relit et corrige → Inventaire. Espèce non
documentée : ajout par photo bloqué, le temps que Hermes rédige la fiche sourcée (#65). La photo
n'est jamais conservée. Non requis par le critère de succès.

**P10 — Le dialogue expert (cible produit, non planifié dans le PoC).** Arnaud pose une question
à l'agent — « des taches brunes sur le Croton, c'est grave ? » — avec une photo de l'état de la
plante. L'agent répond en s'appuyant sur la mémoire de l'espèce, l'historique de la plante
(Déclarations, États, Conseils passés) et la photo. Placement dans la ROADMAP à décider.

**P9 — Évaluer.** Après chaque Sollicitation poussée ou Conseil demandé : pertinent, non
pertinent ou dangereux (motif obligatoire). À chaud, Arnaud répond au message dans Hermes, qui
retrouve l'item par la référence en fin de texte (`réf. S412`, `réf. C87`) ; à froid, il note ou
rattrape depuis le Journal (E7). Le journal accumule et produit les stats S1-S4 sur 3 mois
(règles de calcul : ADR 0010, tranché au grilling #22 du 30/11/2026).

## 6. Features — spécifications grossières

Format : but / entrées → sorties / limites / jalon / ADRs / issues. Le détail d'acceptation vit
dans les issues GitHub ; les sketchs d'écrans dans `docs/design/ecrans.md`.

### M1 — Boucle dégradée (lecture)

**F1 — Polling des Sources → snapshots SQLite.** Voir l'environnement en continu.
`GET /api/states` + `/api/states/{id}` (Airzone par pièce, MET) → snapshots horodatés SQLite,
cadence 15-60 min configurée. Limites : lecture seule stricte, échec clair sans
`HA_BASE_URL`/`HA_TOKEN`, aucune valeur inventée (loi `SPEC.md`). Jalon M1 · ADR 0003/0005 ·
issues #4 #5 #7.

**F2 — Règles d'États climatiques.** Mesures → États discrets testables (air sec, froid,
sombre…). Entrées : snapshots + seuils par pièce/plante. Sorties : État courant par plante.
Limites : déterministe, testé sur fixtures M0 ; seuils = données révisables, jamais codées en dur.
Jalon M1 · ADR 0002 · issue #6.

**F3 — Déclarations (stockage + API).** Capter ce que les Sources ne voient pas.
`POST /declarations` (bearer) : plante, type, date, note optionnelle. Types fermés au produit :
**arrosage, rempotage, taille, bouturage, engrais** — champ `type` libre en schéma pour étendre
sans migration. Limites : authentifié, pas de suppression (l'historique est une vérité).
Jalon M1 · issues #7 #8.

### M2a — Conseil & canal (à la demande)

**F4 — Inventaire YAML.** La vérité sur les plantes : espèce, pot, pièce, exigences (seuils).
YAML versionné en volume, écrit par l'UI (F13), lu par règles et LLM. Limites : un Conseil ne
s'appuie jamais sur une espèce absente de l'Inventaire. Jalon M2a · ADR 0007 · issue #9.

**F5 — Interface LLM isolée.** Formuler les Conseils. Primaire OpenRouter free, repli plateforme
z.ai, contrat unique isolé du reste du code, timeout et repli testés. Limites : le LLM est **borné
à la formulation** — il ne décide pas. Jalon M2a · ADR 0006 · issue #10.

**F6 — Génération de Conseil.** La sortie de la Boucle. Entrées : États + Inventaire + historique
(Déclarations). Sortie : Conseil en français, actionnable, daté. Limites : pas d'espèce hors
Inventaire ; un Conseil dangereux est un défaut bloquant (S2). Jalon M2a · ADR 0002 · issue #11.

**F7 — Serveur MCP.** Exposer la Boucle à Hermes : `get_states`, `get_advice`, `declare_care`
(générique, type en paramètre — remplace `declare_watering`), `get_history`, `get_alerts`.
Limites : lecture + déclaration seulement, authentifié. Jalon M2a · ADR 0004 · issue #12.

**F8 — Toolset Hermes à la demande.** P1 et P2 dans WhatsApp/Telegram : le toolset jardinier
branché sur F7, réponses courtes au vocabulaire du glossaire. Jalon M2a · ADR 0004 · issue #13.

### M2b — L'agent prend l'initiative

**F9 — Récap hebdomadaire.** Job planifié : agrégat de la semaine (États, Conseil actionnable,
rappels), **ouvert par les entretiens dus** — arrosage ou engrais en retard d'après la dernière
Déclaration et les fréquences de la connaissance de domaine pour la saison courante. Un récap qui
n'est pas actionnable ne compte pas pour S3. Jalon M2b · ADR 0004 · issue #25.

**F10 — Alertes (État hors zone, entretien en retard).** Polling horaire → message Hermes ciblé.
Déclencheurs : un État hors zone (Sources climatiques), **ou un entretien en retard** — dernière
Déclaration vs fréquence saisonnière de la connaissance de domaine : le substitut du capteur de
sol en Mode dégradé. Anti-spam : fenêtre de silence par plante et par type d'alerte. Jalon M2b ·
ADR 0004 · issue #14.

**F11 — Guidance saisonnière.** La main tendue (P5). Entrées : calendrier saisonnier en data
(espèce × fenêtres rempotage/taille/bouturage/engrais, issu de `docs/knowledge/`) × Inventaire.
Sorties : Sollicitation dédiée à l'ouverture d'une fenêtre + nudge dans le récap seulement s'il
se lit (décision Arnaud 2026-12-13 : le récap ne passe plus l'inventaire en revue — défauts,
actions à date, fenêtre qui s'ouvre sous 14 jours, bascule de saison de la semaine). Limites :
déclenchement déterministe (calendrier = règles, ADR 0002), LLM formule. Jalon M2b · issue
(nouvelle).

### M3 — UI & auth

**F12 — Skeleton + auth PIN.** Next.js *static export* servi par FastAPI (container unique),
auth PIN/bearer, accès tailnet. Jalon M3 · ADR 0003 · issues #15 #18.

**F13 — Inventaire CRUD.** Liste (E2) + formulaire (E4), écriture du YAML (F4) en volume,
validation des champs, autocomplétion d'espèce depuis la connaissance de domaine. Jalon M3 ·
issue #17.

**F14 — Fiche plante.** Identité (espèce, pot, pièce), exigences, badge d'État hors zone en
lecture seule, historique (Déclarations + Conseils), actions rapides (F16). Jalon M3 · issue
(nouvelle).

**F15 — Observatoire « Boucle ».** Vue unique : États courants par plante, Sources en ligne
(dernier polling), dernière activité (Déclarations + Sollicitations), alertes actives. Lecture
seule. Jalon M3 · issue #28.

**F16 — Déclaration express.** Boutons sur la fiche (E5) → `POST /declarations`. Le geste
« je suis devant la plante ». Jalon M3 · issue (nouvelle).

### M4 — Source image

**F17 — Source image.** Caméra Netatmo du salon, frame lue via `camera_proxy` à chaque cycle,
analysée en mémoire sur la zone des plantes puis jetée : seul le Relevé lumière est historisé
(sombre / naturelle / artificielle, luminance relative). La Boucle s'élargit sans casser M1-M3.
Jalon M4 · issue #20 (téléphone-caméra #19 reporté post-PoC).

**F18 — Préremplissage photo (expérimental).** Photo depuis le formulaire (E4) → vision LLM (trois
candidats) → champs préremplis depuis la mémoire sourcée de l'agent → relecture d'Arnaud avant
écriture. Survie : bonne espèce en premier candidat pour ≥ 4 plantes sur 6. Non requis par
S1-S4. Jalon M4 · issue #21.

**F21 — Mémoire sourcée de l'agent.** Connaissance par espèce (champs d'Inventaire, exigences,
sources citées) dans une base versionnée en ajout seul ; amorcée par les 25 fiches de
`docs/knowledge/` (#21), enrichie par Hermes — recherche web sourcée — pour toute espèce inconnue
(#65). Jalon M4 · issues #21 #65.

### M5 — Évaluation

**F19 — Journal de pertinence.** Chaque Sollicitation poussée et chaque Conseil demandé reçoit
une Notation (pertinent / non pertinent / dangereux), par Hermes (tool `rate`, référence dans le
texte) ou par l'UI (E7). Chaque Conseil garde son prompt et ses facteurs pour repérer les cas
multi-facteur. Stats S1-S4, couverture et continuité sur la Période d'évaluation, servies par
`GET /evaluation`, le Journal et le tool `get_evaluation`. Limites : règles de calcul figées par
l'ADR 0010 ; une Notation « dangereux » ne bloque rien en direct. Jalon M5 · ADR 0010 ·
issue #22.

**F20 — Verdict go/no-go.** Document d'évaluation sur S1-S4, décision produit actée. Jalon M5 ·
issue #23.

### M6 — Plantes d'extérieur

**F22 — Plantes d'extérieur.** L'agent suit des plantes dehors avec la même Boucle : une Pièce
extérieure (climat = météo met.no) découpée en Zones (exposition, abri, décalage de température
non calibré), des champs d'Inventaire (`zone`, `mode` pot / pleine terre, `hivernage`,
`arrosage_exterieur`, `fragile_vent`), pas d'États d'humidité dehors, et des États sur
prévisions : gel prévu (48 h, seuil de froid de l'espèce), vent fort et orage/grêle (24 h, plantes
`fragile_vent` seulement). La pluie, observée ou prévue, repousse le conseil d'arrosage sans créer
de Déclaration. Rentrée et sortie d'une plante en pot sont des Déclarations (`declare_care`, deux
boutons sur la fiche) qui changent sa pièce. Limites : l'appel `weather.get_forecasts` est une
exception à l'ADR 0005 (ADR 0015) ; le décalage de Zone n'est pas calibré ; les Sollicitations
extérieures comptent dans S1 dès le déploiement (ADR 0014). Amorce : 3 à 6 plantes dans 2 zones.
Jalon M6 · ADR 0014, 0015 · issue #123.

## 7. Connaissance de domaine

`docs/knowledge/entretien-plantes-interieures.md` (sources horticoles citées) : exigences par
espèce (seuils) et calendrier saisonnier des cinq actions. Rôle : **données** révisables — elles
alimentent le YAML de l'Inventaire (F4/F13) et le calendrier des règles (F11), jamais de la
logique codée en dur.

Depuis le 29/11/2026, cette connaissance devient la **mémoire sourcée de l'agent** (F21) : une
base versionnée qu'il écrit lui-même (Hermes, recherche web, sources citées) et que l'app lit pour
préremplir l'Inventaire. Les 25 fiches markdown en sont l'amorce, puis restent en archive
narrative (divergences, zones fragiles). L'Inventaire reste la vérité des plantes suivies
(ADR 0007).

## 8. Points ouverts

- **Dialogue expert avec photo (P10)** : cible produit du principe n°2 ; Avis de l'expert livré
  par l'ADR 0012. Les **plantes d'extérieur** sont entrées au périmètre en M6 (#123).
- **Plan de la maison et du jardin** avec la position des plantes : idée non cadrée, après M6.
- **Tendance des États et vue calendrier d'entretien** dans l'observatoire : candidats pour le
  design pass, non requis par les parcours du PoC.
- **Design system** : session dédiée, à partir de `docs/design/ecrans.md`.
