---
version: 1
slug: "ui"
primary_target: "ui"
related_targets: []
---

# Surface brief — AgentJardinier app M3 (ui/) — refonte DA v3 « Herbier & précision domotique »

## Scope & mode

Toute l'UI : E1 PIN, Tableau de bord (nouvel accueil), E2 Inventaire, E3 fiche + E5
Déclaration express, E4 formulaire, E6 observatoire Boucle, E7 journal de pertinence.
Next.js *static export* servi par FastAPI, derrière tailnet, auth PIN. Mode **Operate**.
Mobile (au pied de la plante) **et** desktop (au bureau) sont deux usages de premier
rang. Light **et** dark livrés. Remplace « Le Folio Botanique » (DA v2, partie au musée
au commit de la refonte).

## Audience & job

Arnaud, unique utilisateur. Mobile : debout, téléphone dans une main, arrosoir dans
l'autre — déclarer en un geste, voir les États d'un coup d'œil. Desktop : suivi de la
semaine, observatoire, édition de l'Inventaire. Libellés en glossaire `CONTEXT.md`
uniquement ; aucun jargon de dev à l'écran (pas de codes F/P/ADR, pas d'endpoint, pas
de nom de fonction). L'UI reflète et saisit, ne pousse jamais (Hermes seul canal
d'initiative) ; aucune action qui écrit dans Home Assistant. Les 5 types de
Déclaration actés (arrosage, rempotage, taille, bouturage, engrais), pas un de plus.
Aucune donnée inventée : un bloc sans donnée réelle est omis ou dit qu'il attend.

## Direction choisie

**Référence épinglée par Arnaud (28/11/2026) : l'export Google Stitch
« AgentJardinier Botanical System »** — archivé dans `.impeccable/mocks/reference/stitch/`
(captures des 13 écrans + design system). Décisions du grilling du 28/11 :

1. Monde visuel Stitch intégral (palette, Crimson Pro, conteneurs sauge, rayons doux,
   pastilles, mises en page) ; **contenu réel** (API + glossaire), sections sans donnée
   omises.
2. Navigation : sidebar desktop ≥1024 (260px) + bottom nav mobile ; 4 entrées :
   Tableau de bord (accueil `/`), Inventaire (`/inventaire`), Boucle, Journal.
3. Ajouts retenus : Tableau de bord + calendrier de la semaine (endpoint lecture seule
   `GET /calendar` depuis `calendar.yaml`) ; notation Pertinent / Non pertinent sur la
   fiche (portée par la dernière Sollicitation de la plante — la Sollicitation reste
   l'unité notée) ; jauges climat de la pièce vs seuils résolus sur la fiche ; encart
   « Préremplir par photo » désactivé marqué M4.
4. Retirés : jargon technique, « Brumiser tout le salon », « Interroger Home
   Assistant », la Brumisation comme type de Déclaration.
5. Illustrations : silhouettes SVG par espèce redessinées dans la tuile Stitch
   (hors ligne, recolorées par État) ; les raster Stitch hébergés chez Google sont
   écartés.

Écarts assumés à la référence, imposés par le craft floor : pas de kicker au-dessus
des titres (la pièce passe dans la ligne méta sous le nom), icônes en SVG inline
(Material Symbols, Apache 2.0) au lieu de la police d'icônes CDN, polices auto-hébergées
(KNAS hors ligne).

## Direction contract

THESIS: L'app est un carnet d'herbier contemporain tenu avec la rigueur d'un
observatoire domotique — titres botaniques en Crimson Pro, surfaces minérales sauge,
mesures nettes en mono, un vert forêt qui agit et une terre cuite qui alerte ; elle
refuse le tableau de bord SaaS générique, le jargon de dev à l'écran et tout retour du
Folio (pas de tampon incliné, pas de filet sépia, pas de crème).

OWN-WORLD: Light = surface #FBFBF9, conteneurs #F0F3EF / #E4EAE2, tuiles internes
#FFFFFF, encre #1E2421, outline #707E75 (bordures à 15 %), primaire vert forêt #1B4332
(accent #2D6A4F, secondaire #406A55), terracotta #964527. Dark = surface #131715,
conteneurs #1B221E / #232D28, encre #E1E6E2, primaire #74C69D, terracotta #F49774.
États : succès #15803D (dans la zone), ambre #B45309 (air sec / hors zone), bleu
#1D4ED8 (froid, gel), rouge #B91C1C (retard, destructif). Crimson Pro 600 (titres,
noms de plantes, espèces en italique) + Commissioner (interface) + Source Code Pro
(mesures). Rayons 6/10/14/20/28 + pastilles ; ombres quasi absentes (bordures
outline/15), bottom-sheet mobile avec ombre douce teintée vert ; motion ease-out
120-220ms.

STORY: Arnaud ouvre l'app sur le Tableau de bord : le soin prioritaire, le prochain
arrosage et la guidance de saison d'un regard, la semaine en calendrier, le climat
par pièce. Devant la plante il ouvre la fiche, déclare en un tap (tuile « Arrosage —
dernier il y a 6 j ») et le retour tombe sous le pouce. Au bureau, l'observatoire
montre Sources et matrice des États ; le journal note la pertinence. L'UI reflète et
saisit — elle ne pousse pas.

FIRST VIEWPORT: Desktop 1440 : sidebar 260 (marque, 4 entrées, encart santé des
Sources, session PIN + Verrouiller en pied) ; contenu max 1280 : titre Crimson 40
« Tableau de bord », actions à droite (« Déclarer un soin » primaire) ; rangée de
trois cartes (soin prioritaire, prochain arrosage, guidance saisonnière) ; calendrier
7 jours (jour courant cerné vert forêt) à gauche, climat par pièce + météo + dernière
Sollicitation à droite. Mobile 390 : en-tête sticky, mêmes blocs empilés, calendrier
en liste de jours, bottom nav 4 icônes. Interaction signature : la Déclaration
express depuis une tuile de la fiche, confirmée sous le pouce.

FORM: Chosen form = référence externe épinglée par l'utilisateur (export Google Stitch,
13 écrans), adaptée au contenu réel par le grilling du 28/11/2026 ; build code-led
(surface Operate), les captures Stitch servent de référence de critique au finish.
SEED REFERENCE: seed: none (direction pinned by user — Stitch export)

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish
review, the verdict, and DESIGN.md (+ sidecar) rewritten for the new world.
