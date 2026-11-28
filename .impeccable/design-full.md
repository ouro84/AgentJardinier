---
name: AgentJardinier
description: Herbier & précision domotique - a contemporary herbarium notebook kept with the rigor of a home-automation observatory; botanical Crimson Pro titles, mineral sage containers, crisp mono measures, a forest green that acts and a terracotta that marks the pot.
colors:
  surface: "#fbfbf9"
  conteneur: "#f0f3ef"
  conteneur-haut: "#e4eae2"
  tuile: "#ffffff"
  encre: "#1e2421"
  encre-douce: "#57645c"
  outline: "#707e75"
  bord: "rgb(112 126 117 / 0.2)"
  bord-fort: "rgb(112 126 117 / 0.42)"
  primaire: "#1b4332"
  primaire-survol: "#24563f"
  sur-primaire: "#ffffff"
  accent: "#2d6a4f"
  sauge: "#e8efe9"
  terre: "#964527"
  terre-fond: "#f8ebe4"
  succes: "#15803d"
  succes-fond: "#eaf6ee"
  ambre: "#b45309"
  ambre-fond: "#fdf3e3"
  bleu: "#1d4ed8"
  bleu-fond: "#ecf1fd"
  teal: "#0e7490"
  teal-fond: "#e6f4f7"
  orange: "#c2410c"
  orange-fond: "#fdeee6"
  rouge: "#b91c1c"
  rouge-survol: "#991b1b"
  rouge-fond: "#fdecec"
  sur-danger: "#ffffff"
  voile: "rgb(19 23 21 / 0.42)"
typography:
  display:
    fontFamily: "Crimson Pro, Georgia, serif"
    fontSize: "40px"
    fontWeight: 600
    lineHeight: "48px"
    letterSpacing: "-0.5px"
  headline:
    fontFamily: "Crimson Pro, Georgia, serif"
    fontSize: "22px"
    fontWeight: 600
    lineHeight: "28px"
  title:
    fontFamily: "Crimson Pro, Georgia, serif"
    fontSize: "19px"
    fontWeight: 600
    lineHeight: 1.2
  espece:
    fontFamily: "Crimson Pro, Georgia, serif"
    fontSize: "14px"
    fontWeight: 400
  body:
    fontFamily: "Commissioner, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Commissioner, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 600
  parole:
    fontFamily: "Commissioner, system-ui, sans-serif"
    fontSize: "14.5px"
    fontWeight: 400
    lineHeight: 1.6
  mesure:
    fontFamily: "Source Code Pro, ui-monospace, monospace"
    fontSize: "13.5px"
    fontWeight: 500
    fontFeature: "\"tnum\" 1"
rounded:
  sm: "6px"
  base: "10px"
  md: "14px"
  lg: "20px"
  xl: "28px"
  pastille: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  carte: "18px"
  carte-bureau: "26px"
  page: "16px"
  page-bureau: "44px"
components:
  bouton-primaire:
    backgroundColor: "{colors.primaire}"
    textColor: "{colors.sur-primaire}"
    rounded: "{rounded.sm}"
    padding: "0 18px"
    height: "44px"
  bouton-primaire-hover:
    backgroundColor: "{colors.primaire-survol}"
  bouton-second:
    backgroundColor: "{colors.conteneur}"
    textColor: "{colors.primaire}"
    rounded: "{rounded.sm}"
    padding: "0 18px"
    height: "44px"
  bouton-second-hover:
    backgroundColor: "{colors.conteneur-haut}"
  bouton-danger:
    backgroundColor: "{colors.rouge}"
    textColor: "{colors.sur-danger}"
    rounded: "{rounded.sm}"
    padding: "0 18px"
    height: "44px"
  bouton-danger-hover:
    backgroundColor: "{colors.rouge-survol}"
  puce:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.encre}"
    rounded: "{rounded.pastille}"
    padding: "0 16px"
    height: "40px"
  puce-active:
    backgroundColor: "{colors.primaire}"
    textColor: "{colors.sur-primaire}"
  pastille-ok:
    backgroundColor: "{colors.succes-fond}"
    textColor: "{colors.succes}"
    rounded: "{rounded.pastille}"
    padding: "2px 10px"
  pastille-air-sec:
    backgroundColor: "{colors.ambre-fond}"
    textColor: "{colors.ambre}"
    rounded: "{rounded.pastille}"
    padding: "2px 10px"
  pastille-air-humide:
    backgroundColor: "{colors.teal-fond}"
    textColor: "{colors.teal}"
    rounded: "{rounded.pastille}"
    padding: "2px 10px"
  pastille-froid:
    backgroundColor: "{colors.bleu-fond}"
    textColor: "{colors.bleu}"
    rounded: "{rounded.pastille}"
    padding: "2px 10px"
  pastille-chaud:
    backgroundColor: "{colors.orange-fond}"
    textColor: "{colors.orange}"
    rounded: "{rounded.pastille}"
    padding: "2px 10px"
  pastille-retard:
    backgroundColor: "{colors.rouge-fond}"
    textColor: "{colors.rouge}"
    rounded: "{rounded.pastille}"
    padding: "2px 10px"
  carte:
    backgroundColor: "{colors.conteneur}"
    textColor: "{colors.encre}"
    rounded: "{rounded.lg}"
    padding: "{spacing.carte}"
  tuile:
    backgroundColor: "{colors.tuile}"
    textColor: "{colors.encre}"
    rounded: "{rounded.base}"
    padding: "12px 14px"
  carte-plante:
    backgroundColor: "{colors.conteneur}"
    textColor: "{colors.encre}"
    rounded: "{rounded.lg}"
    padding: "14px"
  champ:
    backgroundColor: "{colors.tuile}"
    textColor: "{colors.encre}"
    rounded: "{rounded.sm}"
    padding: "10px 14px"
    height: "48px"
  nav-laterale-active:
    backgroundColor: "{colors.primaire}"
    textColor: "{colors.sur-primaire}"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "46px"
  nav-basse-active:
    backgroundColor: "{colors.sauge}"
    textColor: "{colors.primaire}"
    rounded: "{rounded.pastille}"
    height: "48px"
  echeance-arrosage:
    backgroundColor: "{colors.bleu-fond}"
    textColor: "{colors.bleu}"
    rounded: "{rounded.sm}"
    padding: "5px 9px"
  echeance-engrais:
    backgroundColor: "{colors.ambre-fond}"
    textColor: "{colors.ambre}"
    rounded: "{rounded.sm}"
    padding: "5px 9px"
  echeance-retard:
    backgroundColor: "{colors.rouge-fond}"
    textColor: "{colors.rouge}"
    rounded: "{rounded.sm}"
    padding: "5px 9px"
  choix-type:
    backgroundColor: "{colors.tuile}"
    textColor: "{colors.encre}"
    rounded: "{rounded.sm}"
    height: "72px"
  choix-type-active:
    backgroundColor: "{colors.primaire}"
    textColor: "{colors.sur-primaire}"
  bouton-note-pertinent:
    backgroundColor: "{colors.tuile}"
    textColor: "{colors.succes}"
    rounded: "{rounded.pastille}"
    padding: "0 14px"
    height: "36px"
  bouton-note-non-pertinent:
    backgroundColor: "{colors.tuile}"
    textColor: "{colors.rouge}"
    rounded: "{rounded.pastille}"
    padding: "0 14px"
    height: "36px"
  feuille-declaration:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.encre}"
    rounded: "{rounded.xl}"
    padding: "10px 18px 18px"
    width: "480px"
  toast:
    backgroundColor: "{colors.primaire}"
    textColor: "{colors.sur-primaire}"
    rounded: "{rounded.md}"
    padding: "12px 16px"
---

# Design System: AgentJardinier

## Overview

**Creative North Star: "Herbier & précision domotique"**

The app is a contemporary herbarium notebook kept with the rigor of a home-automation observatory. Botanical titles, plant names and Latin species are set in Crimson Pro; the interface speaks Commissioner; every measured value (temperature, humidity, ages, counters, PIN digits) is set in Source Code Pro with tabular numerals. Surfaces are mineral: a near-white page, sage containers with a 1px outline-tinted border, white inner tiles that hold the readings and the botanical drawings. One forest green acts (primary buttons, the current navigation entry, the toast, today in the calendar); terracotta is the pot and the structural gestures; a small set of state hues (succès, ambre, bleu, teal, orange, rouge) carries the État of each plant, always as a tinted pill or a recolored leaf, never as a painted card. The direction was pinned by the user on a Google Stitch export (« AgentJardinier Botanical System », archived in `.impeccable/mocks/reference/stitch/`) and adapted to real content by the grilling of 2026-11-28.

Density is calm but complete. Mobile is the gesture at the foot of the plant: sticky header, stacked blocks, a bottom nav under the thumb, the Déclaration rising as a bottom sheet with the confirmation landing as a toast under the thumb. Desktop is the follow-up at the desk: a 260px sage sidebar (brand, four entries, Sources health, PIN session), content capped at 1280px, 40px Crimson titles and multi-column grids. The UI reflects and captures, it never pushes: no control writes to Home Assistant, the only write is a Déclaration (exactly 5 types: arrosage, rempotage, taille, bouturage, engrais) or a Pertinent / Non pertinent rating. Labels are glossary French from `CONTEXT.md`, with no dev jargon on screen; a block without real data is omitted or says it is waiting.

The world refuses the generic SaaS dashboard and any return of its replaced predecessor, « Le Folio Botanique » (DA v2), retired by this redesign. Light and dark ship as one world: dark is a deep green-black (`#131715` family) with a mint primary and luminance-translated state hues; values live in the sidecar's `darkMode`. Motion is short and ease-out (120ms state changes, 220ms entrances), with every entrance gated behind `prefers-reduced-motion`.

Deliberate deviations from the Stitch reference: no eyebrow or kicker above any heading (the room moves into the meta line under the name); icons are inlined SVG paths from Material Symbols (Apache-2.0) and the three families are self-hosted woff2, with no icon font and no CDN, because the KNAS is offline; the species illustrations are offline SVG line drawings instead of Stitch's Google-hosted rasters; the Stitch 4px side stripe on the Conseil card became a 1px primaire-tinted border (finish review).

**Key Characteristics:**
- Crimson Pro 600 for titles and plant names, Crimson Pro italic for species, Commissioner for the interface, Source Code Pro 500 tabular for every measure; all self-hosted
- Mineral layering: near-white surface, sage containers (radius 20px), white inner tiles (radius 10px), 1px outline borders at 20% alpha
- One forest green that acts; terracotta for the pot and structural gestures; État carried by tinted pills and the recolored leaf
- Soft radii scale 6 / 10 / 14 / 20 / 28 plus full pills for États, filters, ratings
- Near-flat depth: only the bottom sheet and the toast cast a soft green-tinted shadow
- Sidebar 260px at ≥1024px, bottom nav of 4 entries below; light + dark; ease-out motion 120-220ms, reduced-motion gated

## Colors

A mineral sage palette: near-white and sage carry the page, one forest green acts, terracotta grounds the pot, and six state hues each come as an ink plus a pale ground. Dark values for every token live in the sidecar (`darkMode`); the frontmatter carries the light canonicals.

### Primary
- **Vert forêt** (primaire): the acting color. Primary buttons, the current sidebar entry (filled), the current bottom-nav label, pressed filter chips and Déclaration types, the toast, every h1-h3, filled PIN dots and the validate key, and the 2px ring around today in the desktop calendar. Hover deepens to **vert forêt survol** (primaire-survol). Ink on it is **sur primaire** (white in light, deep green `#082b1c` in dark).
- **Vert feuille** (accent): the focus ring (2px outline, 2px offset), the caret, focused field borders, and the resting leaf fill of the botanical drawings (`--feuille` default, État « dans la zone »).
- **Sauge** (sauge): the quiet green ground. Today's row in the calendar, the seasonal guidance box, the weather strip, the active bottom-nav icon pill, the agent's round avatar, hover on Déclaration tiles and PIN keys.

### Secondary
- **Terre cuite** (terre / terre-fond): the pot of every botanical drawing (stroke terre on terre-fond) and the structural Déclaration family (rempotage, taille, bouturage) in history rounds and icons. It is a material color, not an alarm.

### Tertiary
State hues, always used as an ink on its own pale ground (the `-fond` token), in pills, calendar items, history rounds and gauges:
- **Succès** (succes): « Dans la zone », Sources ok, the Pertinent rating, the gauge's comfort band (succes at 18%).
- **Ambre** (ambre): air sec, and the engrais family.
- **Bleu** (bleu): froid and gel, and the arrosage family (calendar items, water-drop icons).
- **Teal** (teal): air humide.
- **Orange** (orange): chaud and canicule; also the kalanchoe flowers.
- **Rouge** (rouge): retard, errors, the Non pertinent rating, destructive buttons (hover rouge-survol), a failing Source.

### Neutral
- **Surface** (surface): the page ground, inputs-adjacent chip ground, the bottom sheet.
- **Conteneur** (conteneur) and **conteneur haut** (conteneur-haut): sage containers (cards, the sidebar, the secondary button) and their hover / track / skeleton step.
- **Tuile** (tuile): white inner tiles inside containers: measures, illustrations, entries, Sollicitations, form fields, PIN keys.
- **Encre** (encre): all body text. **Encre douce** (encre-douce): meta lines, labels, units, placeholders, inactive navigation.
- **Bord** (bord): the 1px border of every container and divider. **Bord fort** (bord-fort): interactive borders (chips, fields, secondary buttons, rating buttons, Déclaration tiles), table header rules, dashed waiting states, the sheet handle. **Outline** (outline): field hover border only.
- **Voile** (voile): the scrim behind the Déclaration sheet.

### Named Rules
**The One Acting Green Rule.** Forest green fills only what acts or what is current: the primary button, the current entry, a pressed choice, the toast, today. Everything at rest is sage, white or near-white.

**The Ink-on-Its-Ground Rule.** A state hue never appears as a solid fill. It is always its ink on its own `-fond` ground (pills, calendar items, rounds), or a leaf tint in a drawing. Rouge is reserved for retard, errors, Non pertinent and destructive actions.

## Typography

**Display Font:** Crimson Pro (fallback Georgia, serif), self-hosted variable woff2 200-900, roman and true italic
**Body Font:** Commissioner (fallback system-ui, sans-serif), self-hosted variable woff2 400-700, roman only
**Label/Mono Font:** Source Code Pro (fallback ui-monospace, monospace), self-hosted variable woff2 400-600

**Character:** a bookish old-style serif for what is botanical (titles, names, species) against a clean humanist grotesque for the interface, with a drafting mono for every number the Sources measure. The three ship beside the code with their OFL (`ui/src/fonts/OFL.txt`); `font-synthesis: style` is set globally: Commissioner ships no italic cut, so the agent's italic voice is synthesized, as in the Stitch reference; weights are never faked.

### Hierarchy
- **Display** (Crimson 600, 40px / 48px, -0.5px): page titles at ≥1024px and the fiche plant name; 24px / 30px in the mobile sticky header, 30px on the PIN card.
- **Headline** (Crimson 600, 22px / 28px): card heads at ≥1024px (20px / 26px on mobile), signal-card values (21-22px), the fiche name on mobile, bottom-sheet title (24px).
- **Title** (Crimson 600, 19px, 1.2): plant names on inventory cards (22px at ≥1024px), room names in the climate block.
- **Espèce** (Crimson italic 400, 14px, encre douce): Latin species names everywhere; 16px in the form's species field.
- **Body** (Commissioner 400, 14px, 1.45): base text; definition rows 13.5px; fields 15px.
- **Label** (Commissioner 600, 13px): field labels, signal-card labels, Déclaration tile names, filter chips (14px), navigation (14.5px sidebar, 11px bottom nav).
- **Parole** (Commissioner 400 italic, synthesized, 14.5px, 1.6, max 75ch): the agent's words (Conseil, Sollicitation) inside a white tile, quoted with « ». History notes and the fiche meta line share the italic.
- **Mesure** (Source Code Pro 500, 13.5px, tabular): temperatures, humidities, rhythms, ages (« il y a 2 j »), card meta; 15px in room tiles and gauges, 22px on PIN keys.

### Named Rules
**The Botanical Serif Rule.** Crimson Pro carries what belongs to the herbarium (page and card titles, plant and room names, species in true italic) and nothing else. Buttons, labels, navigation and paragraphs stay Commissioner.

**The Measured-Mono Rule.** Every value a Source measures or a clock dates goes to Source Code Pro 500 with tabular numerals, sentence case, no letterspacing. The mono never carries a sentence.

## Layout

Mobile-first, served as a static export. Below 1024px: a sticky header (blurred surface at 92%, 1px bottom border) holding an optional round back button, the 24px title, a 12px meta line and the actions; content padded 16px with 104px bottom room for the fixed bottom nav (4 equal entries, 48px targets, safe-area aware). Blocks stack with a 16px gap; filter chips scroll horizontally edge to edge.

At ≥1024px the shell becomes a grid: a 260px sticky sage sidebar and a content column capped at 1280px, padded 28px 44px 56px. The header turns static with a breadcrumb above the 40px title and actions aligned to its baseline; block gap grows to 24px; cards pad 26px. Grids: signal cards 3 columns; inventory 2 columns from 720px and 3 from 1280px; the dashboard main grid adds a 340px right column at 1440px; the fiche runs `1fr / 400px`; the form runs `360px / 1fr` (400px at 1280px); the observatory runs 5fr / 7fr; Sollicitations 2 then 3 columns at 1440px. The week calendar is a list of day rows on mobile and a 7-column grid at ≥1280px. Mobile and desktop share one DOM order (`display: contents` columns with `order`), so the thumb reaches the Déclaration tiles first.

Spacing rhythm: 4 / 8 / 12 / 16 / 24px, with 18px (mobile) and 26px (desktop) card padding. Breakpoints: 720, 1024, 1280, 1440px.

## Elevation & Depth

Depth is tonal layering, not shadow: near-white surface, sage containers on a 1px bord border, white tiles inside them. Hover strengthens a border (bord to bord-fort, or a 40% primaire tint on plant cards) or steps a ground (conteneur to conteneur-haut); nothing lifts. Only two floating elements cast a shadow, both soft and green-tinted in light, black in dark: the Déclaration sheet and the toast. The sticky header and bottom nav use a translucent surface with a 10px backdrop blur instead of a shadow.

### Shadow Vocabulary
- **Ombre feuille** (`box-shadow: 0 -10px 36px rgb(27 67 50 / 0.16)`; dark `rgb(0 0 0 / 0.5)`): the bottom sheet, rising from below.
- **Ombre toast** (`box-shadow: 0 8px 28px rgb(27 67 50 / 0.24)`; dark `rgb(0 0 0 / 0.5)`): the confirmation toast.

### Named Rules
**The Two Floating Things Rule.** Only the Déclaration sheet and the toast float. Cards, tiles, buttons and chips stay flat and separate by tone and a 1px border.

## Shapes

Soft, nested radii that tighten inward: the PIN card and the sheet top at 28px, containers and plant cards at 20px, the calendar frame, Sollicitations and the agent's word tile at 14px, inner tiles, illustrations and entries at 10px, buttons, fields, keys and calendar items at 6px. Full pills (999px) are reserved for États, filter chips, rating buttons, round icon buttons and avatars, and the active bottom-nav icon. Borders are 1px everywhere; waiting states and the photo slot use a 1.5px dashed bord-fort border. The botanical drawings are line work at 1.3px in the encre token, leaf fills in `--feuille`, the pot in terre cuite. The native select arrow is replaced by a drawn Material chevron.

### Named Rules
**The Nested Radius Rule.** A child's radius is smaller than its parent's: 20px container, 10px tile, 6px control. Pills are for state and filters only, never for a primary action button.

## Components

Every control transitions color, background and border in 120ms ease-out. Entrances use 220ms `cubic-bezier(0.2, 0, 0, 1)`: the sheet rises 24px, the toast rises 16px, the scrim fades in 160ms, all inside `prefers-reduced-motion: no-preference`; under `reduce` all transitions drop to 0ms.

### Buttons
- **Shape:** gently rounded (6px), 44px tall, 0 18px padding, Commissioner 600 14px, icon + label with an 8px gap.
- **Primary:** forest green fill, sur-primaire text; hover primaire-survol. Disabled: conteneur-haut fill, encre douce text.
- **Secondary:** conteneur fill, primaire text, 1px bord-fort border; hover conteneur-haut.
- **Danger:** rouge fill, white text (deep red ink in system dark); hover rouge-survol.
- **Icon / round:** 44px square or 40px round; the round back/close button sits on conteneur.
- **Action link:** primaire 600 text with a chevron, underline on hover, 40px target.

### Chips
- **Filter chip (puce):** surface ground, 1px bord-fort, full pill, 40px, Commissioner 600 14px, tabular counts; pressed fills forest green.
- **État pill (pastille):** full pill, 12px 500, a 6px dot in currentColor, the state ink on its `-fond` ground with a 32% currentColor border; « neutre » (no plant, no measure) is encre douce on white.

### Cards / Containers
- **Corner Style:** 20px for cards, 10px for inner tiles.
- **Background:** conteneur cards on the surface; tuile for anything nested inside.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Border:** 1px bord; the Conseil card takes a 1px border of primaire at 40%; a plant in retard takes rouge at 35%.
- **Internal Padding:** 18px mobile, 26px desktop; card heads carry an icon in primaire, a Crimson title, and an optional mono meta on the right.
- **Signal card:** a label / value tile (13px label, Crimson value, 13.5px detail, a state-colored icon top right), the whole card a link.

### Inputs / Fields
- **Style:** white ground, 1px bord-fort, 6px radius, 48px tall, 15px text, label 13px 600 above; textarea 92px min; species field in Crimson italic, numeric fields in mono.
- **Focus:** 2px accent outline at 0 offset and an accent border; hover darkens the border to outline.
- **Error / Disabled:** the error box is rouge on rouge-fond with a 35% rouge border, 13.5px 600, a warning icon; the draft-restored note is succès on succès-fond. The « Préremplir par photo » slot is a dashed disabled block marked M4.

### Navigation
- **Sidebar (≥1024px):** conteneur ground, 1px right border; brand (44px forest-green round logo, Crimson 21px name); entries 46px, icon 22px + Commissioner 600 14.5px in encre douce, hover conteneur-haut + primaire, current entry filled forest green. Below them the Sources box (white tile, one mono line per Source, succès or rouge) and the PIN session footer with « Verrouiller ».
- **Bottom nav (<1024px):** translucent surface with blur, 1px top border, 4 entries (Accueil, Inventaire, Boucle, Journal), icon over an 11px label; the current entry turns primaire 600 and its icon sits in a sauge pill.
- **Breadcrumb (≥1024px):** 14px encre douce above the title, the current crumb in primaire.

### Carte plante (signature)
The inventory card: a white illustration tile (64px square on mobile, 16:9 at ≥1024px) with the species drawing whose leaf takes the État tint, the Crimson name, the État pill top right, the italic species, a meta line (room · pot), retard pills when late, a white tile of mono measures (desktop), and a footer above a 1px border with the last watering and « Fiche plante & Déclarer ». The whole card is a stretched link; the edit pencil sits above it.

### Déclaration express (signature)
On the fiche, five tiles (one per Déclaration type, icon in a family-tinted round, last date in encre douce) open the sheet with plant and type preset. The sheet is a bottom sheet (28px top corners, handle, ombre feuille) below 720px and a centered 480px dialog (20px radius) above: Crimson title, the 5 type tiles in a 3-column grid (pressed = forest green), a « Maintenant / Hier soir » segmented control, an optional note, and a `1fr / 2fr` footer (Annuler, Déclarer …). On success a forest-green toast with a check icon lands under the thumb (80px above the bottom edge on mobile, centered in the content column on desktop) for 4 seconds.

### Notation
Pertinent / Non pertinent as two 36px pill buttons on white with a thumb icon, succès or rouge ink and a 40% tinted border; hover or pressed fills the matching `-fond` and the border goes full ink. The label above reads the current state in French.

### Climat par pièce
One white tile per room: Crimson room name, État pill (or « Pas de mesure » / « Aucune plante »), two conteneur measure cells (Température, Humidité) in 15px mono, the hosted plants in 12.5px; then the outdoor weather on a sauge strip with a gel or canicule pill. On the fiche, gauges show the room value as a 4px marker on an 8px pill track with the comfort band in succès at 18%.

### Feuille d'attente
Loading, empty and error states: a 1.5px dashed bord-fort box on conteneur, 14px encre douce; `role="alert"` switches to rouge on rouge-fond and offers « Nouvel essai ». The raw platform message never reaches the screen.

## Do's and Don'ts

### Do:
- **Do** fill forest green only on what acts or is current (primary button, current entry, pressed choice, toast, today); keep everything at rest sage, white or near-white.
- **Do** show an État as its ink on its own `-fond` ground in a full pill, and tint the drawing's leaf through `--feuille` (accent, ambre, teal, bleu, orange).
- **Do** set every measured value in Source Code Pro 500 with tabular numerals, and every plant name and title in Crimson Pro 600, species in Crimson italic.
- **Do** nest radii inward: 20px container, 10px inner tile, 6px control.
- **Do** ship both themes from the same tokens and keep icons as inline Material Symbols SVG and fonts as self-hosted woff2 (the KNAS is offline).
- **Do** write labels in glossary French (Inventaire, Déclaration, État, Conseil, Sollicitation, Boucle, Sources) and omit a block that has no real data.

### Don't:
- **Don't** put an eyebrow or kicker above a heading; the room or context goes in the meta line under it.
- **Don't** add a side stripe to a card; the Conseil card is distinguished by a 1px primaire border at 40%.
- **Don't** cast a shadow on a card, tile, button or chip; only the Déclaration sheet and the toast float.
- **Don't** paint a whole card in a state hue; state lives in pills, calendar items, rounds and the leaf.
- **Don't** load an icon font, a web font or a raster illustration from a CDN or remote host.
- **Don't** add a Déclaration type beyond the five, a control that writes to Home Assistant, or a screen element that pushes the user; the UI reflects and captures.
- **Don't** show dev jargon (codes, endpoints, function names, raw error messages) on screen.
