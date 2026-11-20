---
version: 1
slug: "ui"
primary_target: "ui"
related_targets: []
---

# Surface brief — AgentJardinier app M3 (ui/)

## Scope & mode

Toute l'UI M3 (E1-E7) : Next.js *static export* servi par FastAPI, mobile-first 390px
derrière tailnet, auth PIN. Mode **Operate** — la tâche d'Arnaud : voir les États d'un
coup d'œil, gérer l'Inventaire, déclarer en un geste devant la plante. Un seul monde
visuel pour toutes les surfaces : La Ligne claire.

## Audience & job

Arnaud, unique utilisateur. Debout devant la plante, téléphone en main (déclaration
express), ou au bureau (observatoire, édition). Il connaît son projet : les libellés
parlent le glossaire (Boucle, Source, Déclaration, État, Conseil, Inventaire,
Sollicitation, Mode dégradé), jamais de jargon de dev (E4/P2/F13/M4/ADR interdits dans
l'UI). Contraintes actées : pas de photo de plante en M3 (placeholder neutre, photos
M4) ; l'UI reflète et saisit, ne pousse jamais — Hermes seul canal d'initiative ;
badges = les 4 États du contrat (air sec, air humide, froid, chaud) + gel/canicule +
retards ; 5 types de Déclaration ; nav = 2 onglets (Inventaire, Boucle).

## Direction choisie

**La Ligne claire** (BD franco-belge, Hergé) — carte « IMPECCABLE'S PICK » de la
deuxième main, choisie par Arnaud sur la page de décision du 20/11/2026. Le monde :
papier planche #F7F3E8, trait noir uniforme 2px (cases, filets, miniatures), aplats
plats sans dégradé ni ombre (vert #4C9F70 = ok, rouge #D64545 = air sec, jaune
#E9B44C = accents/action, ciel #BFE3F0 = fonds de case), gouttières blanches, Rubik
(capitales BD + corps). Geste signature : **la case de planche** — chaque plante une
case bordée noir dont l'aplat de fond EST l'État, la miniature botanique dessinée au
trait recolorée par état, le dernier Conseil dans un phylactère. Écran de référence
(choisi, fixe) : `.impeccable/mocks/decision/ligne-claire.html` (390×844).

## Moment mémorable

Le phylactère : le dernier Conseil du produit — poussé par l'agent via Hermes —
s'affiche en bulle dans la case de la plante, comme la voix de l'agent dans la
planche. L'UI reflète ce que l'agent a dit, elle ne parle pas d'elle-même.

## Décisions non résolues

- Desktop ≥1024px : la planche passe en deux colonnes de cases + observatoire en
  vis-à-vis (split panel style maquette Stitch, refonte en ligne claire) — à caler au
  build.
- Traitement du trait de miniature par espèce (une plante de connaissance de domaine
  sans illustration = silhouette générique recolorée) — à caler au build.
- E7 (journal de pertinence) : pas encore dessiné — à composer en ligne claire quand
  l'écran sera construit (canal de notation toujours ouvert jusqu'à M5).

## Direction contract

THESIS: L'app est une planche de BD franco-belge — chaque plante une case au trait
noir uniforme et aux aplats francs, l'État porté par la couleur de fond de la case,
le Conseil vivant dans un phylactère ; elle refuse le look « app de plantes » aux
cartes molles pastel et le look tableau de bord générique.

OWN-WORLD: Papier planche #F7F3E8 ; trait noir uniforme 2px (bordures de cases,
filets, miniatures botaniques) ; aplats plats : vert #4C9F70 = ok, rouge #D64545 =
air sec, jaune #E9B44C = accents et action primaire, ciel #BFE3F0 = fonds de case ;
gouttières blanches ; Rubik pour capitales BD et corps ; zéro dégradé, zéro ombre
portée, coins de case nets (rayon 0 sur les bordures de trait, arrondis réservés aux
bulles).

STORY: Arnaud repère d'un coup d'œil les cases rouges (hors zone), entre dans une
case comme dans une vignette (fiche plante), déclare en un geste ; l'observatoire se
lit comme une planche d'exposition — Sources → États → activité ; il comprend que
l'agent pilote (les phylactères) et que l'UI reflète et saisit sans jamais pousser.

FIRST VIEWPORT: 390×844 mobile-first, selon l'esquisse choisie
`.impeccable/mocks/decision/ligne-claire.html` : cartouche titre « INVENTAIRE »
(capitales, bordure noire 2px) + sous-ligne « 6 plantes · 4 hors zone · Salon
38 % · 19,8 °C » + bouton « + » carré jaune bordé noir ; chips filtre « Toutes (6) »
/ « Hors zone (4) » ; puis cases réglées une par plante (miniature trait noir
recolorée par état, nom en capitales, latin en petites capitales, « Arrosé il y a N
j ») ; phylactère du dernier Conseil sur la première case hors zone ; bottom nav 2
onglets (Inventaire actif jaune, Boucle). Interaction signature : l'ouverture d'une
case (fiche) = un changement de planche, pas un fade.

FORM: Chosen form = pick card « La Ligne claire » de la deuxième main de direction
(paye servie key a700d5f8, réponse optionId "ligne-claire", buildPath code non
flippé). SEED REFERENCE: seed:cfe23a178afad148

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish
review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.
