---
name: AgentJardinier
description: Le Folio Botanique - the app is a fixed-scale botanical folio; every plant a plate, every Déclaration a dated stamp, every Conseil a graphite margin note.
colors:
  papier: "#f7f3e9"
  plaque: "#fbf8f1"
  plaque-hors: "#f5eddc"
  plaque-retard: "#f6e9e3"
  encre: "#2b2b2b"
  graphite: "#6b6862"
  filet: "#d8cbb4"
  filet-fort: "#a69678"
  vert: "#3e6b4f"
  vert-hover: "#2f5440"
  vert-fond: "#e8efe6"
  ocre: "#8a6510"
  ocre-vif: "#c9a227"
  ocre-fond: "#f3e7c9"
  sur-ocre: "#2b2b2b"
  rouge: "#a63a2e"
  rouge-hover: "#8c2f25"
  rouge-fond: "#f6e8e4"
  gel-fond: "#dde4ee"
  gel-texte: "#41506b"
  canicule-fond: "#f6e3ce"
  canicule-texte: "#8a5a18"
  feuille-air-humide: "#5a8fa6"
  feuille-froid: "#5a7aa6"
  feuille-chaud: "#b5762e"
typography:
  display:
    fontFamily: "Commissioner, sans-serif"
    fontSize: "22px"
    fontWeight: 600
    lineHeight: 1.2
  headline:
    fontFamily: "Commissioner, sans-serif"
    fontSize: "15.5px"
    fontWeight: 600
  title:
    fontFamily: "Commissioner, sans-serif"
    fontSize: "12px"
    fontWeight: 600
    letterSpacing: "0.12em"
  body:
    fontFamily: "Commissioner, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  espece:
    fontFamily: "Commissioner, sans-serif"
    fontSize: "12.5px"
    fontWeight: 400
  annotation:
    fontFamily: "Commissioner, sans-serif"
    fontSize: "12.5px"
    fontWeight: 400
    lineHeight: 1.5
  mono-tete:
    fontFamily: "Source Code Pro, monospace"
    fontSize: "9px"
    fontWeight: 400
    letterSpacing: "0.14em"
  mono-etat:
    fontFamily: "Source Code Pro, monospace"
    fontSize: "10px"
    fontWeight: 400
    letterSpacing: "0.08em"
  mono-tampon:
    fontFamily: "Source Code Pro, monospace"
    fontSize: "9px"
    fontWeight: 400
    letterSpacing: "0.1em"
  mono-mesure:
    fontFamily: "Source Code Pro, monospace"
    fontSize: "11px"
    fontWeight: 400
rounded:
  boite: "2px"
  point: "50%"
spacing:
  ecart: "8px"
  respiration: "10px"
  colonne: "12px"
  page: "14px"
  section: "16px"
components:
  bouton-primaire:
    backgroundColor: "{colors.vert}"
    textColor: "{colors.papier}"
    rounded: "{rounded.boite}"
    padding: "12px 16px"
  bouton-primaire-hover:
    backgroundColor: "{colors.vert-hover}"
  bouton-neutre:
    backgroundColor: "{colors.plaque}"
    textColor: "{colors.encre}"
    rounded: "{rounded.boite}"
    padding: "12px 16px"
  bouton-neutre-hover:
    backgroundColor: "{colors.encre}"
    textColor: "{colors.papier}"
  bouton-destructif:
    backgroundColor: "{colors.rouge}"
    textColor: "{colors.papier}"
    rounded: "{rounded.boite}"
  bouton-plus:
    backgroundColor: "{colors.vert}"
    textColor: "{colors.papier}"
    rounded: "{rounded.boite}"
    size: "42px"
  puce-filtre:
    backgroundColor: "{colors.plaque}"
    textColor: "{colors.encre}"
    rounded: "{rounded.boite}"
    padding: "0 14px"
    height: "40px"
  puce-filtre-active:
    backgroundColor: "{colors.encre}"
    textColor: "{colors.papier}"
  puce-filtre-horszone-active:
    backgroundColor: "{colors.ocre-vif}"
    textColor: "{colors.sur-ocre}"
  plaque-plante:
    backgroundColor: "{colors.plaque}"
    textColor: "{colors.encre}"
    rounded: "{rounded.boite}"
    padding: "9px 12px"
    width: "100%"
  plaque-plante-horszone:
    backgroundColor: "{colors.plaque-hors}"
  plaque-plante-retard:
    backgroundColor: "{colors.plaque-retard}"
  champ:
    backgroundColor: "{colors.plaque}"
    textColor: "{colors.encre}"
    rounded: "{rounded.boite}"
    padding: "10px 12px"
  modal-declaration:
    backgroundColor: "{colors.papier}"
    textColor: "{colors.encre}"
    rounded: "{rounded.boite}"
    width: "340px"
  onglet-active:
    backgroundColor: "{colors.vert}"
    textColor: "{colors.papier}"
    height: "54px"
  badge-gel:
    backgroundColor: "{colors.gel-fond}"
    textColor: "{colors.gel-texte}"
    rounded: "{rounded.boite}"
    padding: "1px 7px"
  badge-canicule:
    backgroundColor: "{colors.canicule-fond}"
    textColor: "{colors.canicule-texte}"
    rounded: "{rounded.boite}"
    padding: "1px 7px"
  badge-retard:
    backgroundColor: "{colors.rouge-fond}"
    textColor: "{colors.rouge}"
    rounded: "{rounded.boite}"
    padding: "1px 7px"
---

# Design System: AgentJardinier

## Overview

**Creative North Star: "Le Folio Botanique"**

The app is a botanical folio kept at fixed scale. Each plant is a plate — a 44×44 miniature on a 1px sepia hairline, aligned on the same baseline across the inventory — and the whole UI reads as a set of quires: a mono head line, a counters line, quiet cream grounds, hairline rules under every section. The world refuses the generic "plant app" look, the dashboard cliché, and any return of the discarded comic-strip world (« La Ligne claire »): no heavy ink borders, no saturated all-over state grounds, no speech bubbles.

The folio carries two ink voices. The agent writes in **graphite italic** — margin annotations (the latest Conseil, readable without navigation) and the Latin species names. Arnaud writes in **full encre**: his Déclarations land as **dated stamps** — a 1.5px outlined box tilted −2°, inked by gesture type (water-green for arrosage, ocre for engrais, full encre for structural gestures). State is not painted loudly: it lives in the recolored leaf of the miniature (via the `--feuille` variable), a mono uppercase state word, and — only for hors zone and retard — a quiet tinted plate ground.

Light and dark are one world. Dark is « le folio sous lampe »: the same folio seen under a lamp, every state color luminance-translated (charbon sépia `#1E1B17` family; exact values in the sidecar's `darkMode` extension), with the dedicated `--sur-ocre` ink token keeping dark ink on ocre fills in both modes. Motion is a page turn, not a dissolve: `steps(2)` jumps only, reduced-motion gated. Zéro ombre, zéro pilule, zéro dégradé; the corner radius ceiling is 2px.

**Key Characteristics:**
- Fixed-scale 44×44 botanical plates on 1px sepia hairlines; radius 2px; zero shadows, zero gradients
- Two ink voices: graphite italic = the agent (annotations, species names); encre + dated stamp tilted −2° = Arnaud
- State system: vert = ok, ocre = hors zone, rouge-fruit reserved for retard + destructive, gel/canicule as tinted labels
- Commissioner 400–700 + Source Code Pro 400–600, self-hosted woff2 (offline KNAS); italics are synthesized (`font-synthesis: style`)
- Step motion: `steps(2)` at 140–160ms (feuille-entre, feuillet-pose, tampon-tombe), never a fade, `prefers-reduced-motion` gated
- Light + dark (« le folio sous lampe »), luminance-translated, `--sur-ocre` ink on ocre fills in both modes

## Colors

A warm paper palette: creams and sepia hairlines carry the page, one botanical green acts, two earth inks (ocre, rouge-fruit) warn, and gel/canicule arrive as small tinted labels. Dark values for every token live in the sidecar (`darkMode`); the frontmatter carries the light canonicals.

### Primary
- **Vert botanique** (`#3e6b4f`): the affirmative ink. Primary buttons and the « + », the active tab, the focus ring, confirmation borders, the arrosage stamp, the ok state word, and the resting leaf fill (`--feuille` default). Hover deepens to **vert botanique profond** (`#2f5440`); **fond vert** (`#e8efe6`) tints confirmations and quick-action hovers.

### Secondary
- **Ocre** (`#8a6510`): the hors-zone voice at text grade — state words (`mot-etat--hors`), hors-zone plate borders, the engrais stamp. **Ocre vif** (`#c9a227`) is the fill grade: the active « hors zone » filter, the air-sec leaf tint, the kalanchoe flowers. **Fond ocre** (`#f3e7c9`) backs badges and the text selection. Ink set on any ocre-vif fill is always **encre sur ocre** (`--sur-ocre`, `#2b2b2b` light / `#1e1b17` dark) — never white, in either mode.

### Tertiary
- **Rouge-fruit** (`#a63a2e`): reserved for retard and destructive. Retard badges (on **fond rouge-fruit** `#f6e8e4`), retard plate borders and grounds, the destructive button (hover `#8c2f25`), error boxes. It never decorates.
- **Gel** (fond `#dde4ee` / texte `#41506b`) and **canicule** (fond `#f6e3ce` / texte `#8a5a18`): weather labels only, small mono caps on tinted ground — never state grounds, never buttons.
- **Feuille tints** — feuille air humide (`#5a8fa6`), feuille froid (`#5a7aa6`), feuille chaud (`#b5762e`): the miniature's leaf recolors by État; air sec borrows ocre-vif, ok keeps vert.

### Neutral
- **Crème chaud** (`#f7f3e9`): the page ground (papier). **Planche crème** (`#fbf8f1`): every resting surface — plates, chips, inputs, keyboard keys. **Planche hors zone** (`#f5eddc`) and **planche retard** (`#f6e9e3`): the only tinted grounds, and they are quiet.
- **Encre pleine** (`#2b2b2b`): Arnaud's ink and all primary text; in dark it becomes the lamp-lit light ink. **Graphite** (`#6b6862`): the agent's ink — annotations, species names, counters, placeholders, secondary mono.
- **Filet sépia** (`#d8cbb4`): the 1px hairline everywhere (borders, rules, dividers). **Filet sépia fort** (`#a69678`): interactive borders (chips, inputs, neutral buttons), the stamp's default ink, underlines of links, and the miniature's pot.

### Named Rules
**The Two Inks Rule.** Two inks, one plate. Graphite italic speaks for the agent — annotations and Latin names, and nothing else. Full encre speaks for Arnaud and for the interface itself. A screen that says something in a third voice is wrong.

**The Fruit-Red Reserve Rule.** Rouge-fruit is reserved: retards, destructive buttons, errors. Ocre carries hors-zone and attention. Vert carries ok and every affirmative action. Gel and canicule are tinted labels, never grounds.

## Typography

**Display Font:** Commissioner (fallback `sans-serif`) — self-hosted variable woff2, weights 400–700, via `next/font/local`
**Body Font:** Commissioner
**Label/Mono Font:** Source Code Pro (fallback `monospace`) — self-hosted variable woff2, weights 400–600

**Character:** a humanist grotesque for the living text, a drafting mono for everything measured or dated — the plate label versus the accession record. No CDN: the KNAS serves offline, the fonts ship beside the code with their OFL.

### Hierarchy
- **Display** (600, 22px, 1.2): screen titles (Inventaire, fiche). Set 18px inside the ≥1024px observatory panel.
- **Headline** (600, 15.5px): plate plant names (truncated, single line) and modal titles (15px).
- **Title** (600, 12px, +0.12em, uppercase): section headers, sitting on a 1px hairline.
- **Body** (400, 14px, 1.5): base text and form fields; definition rows run 13px, quick actions 12.5px.
- **Espece** (400, 12.5px, italic, graphite): Latin species names, everywhere, always italic.
- **Annotation** (400, 12.5px, italic, graphite): the agent's margin voice, opened by a mono caps kicker (8.5px, +0.1em, normal style).
- **Mono-tête** (400, 9px, +0.14em, uppercase, graphite): the folio head line and footers.
- **Mono-état** (400, 10px, +0.08em, uppercase): state words and the état line on plates.
- **Mono-tampon** (400, 9px, +0.1em, uppercase): dated stamps (badges run 9.5px, source words 9.5px).
- **Mono-mesure** (400, 11px, tabular-nums): counters and measurements; PIN cells run 22px mono.

### Named Rules
**The Latin Name Rule.** Species names are always Commissioner italic, sentence case, graphite. The shipped cut has no italic file: the italic is synthesized (`font-synthesis: style`), and that is the system's intent — never substitute small caps or mono for it.

**The Measured-Mono Rule.** Everything that measures or is dated goes to Source Code Pro, uppercase, letterspaced, tabular: the head line, counters, state words, stamps, badges, source words. Living text stays Commissioner. The mono never carries paragraphs.

## Layout

Mobile-first, designed at 390×844, served as a static export. The page frame is a 14px padding (`--folio`); the inventory list runs single-column with an 8px gap between plates; sections follow at 16px; definition rows sit on 1px hairlines with 7px vertical padding. The accueil frame is full-height (`100dvh`): header and bottom nav pinned, the plate list scrolling inside.

Navigation is two tabs (Inventaire, Boucle) at every width below 1024px: a sticky bottom bar, 54px tall, on a 1px filet-fort top rule. At ≥1024px the folio opens « en vis-à-vis »: the plates reflow into a 2-column grid, the observatoire Boucle docks right as a fixed 420px panel (18px gap), and the bottom nav disappears — both quires share one screen. Below 1024px the panel is absent from the DOM render (`display: none`).

Modals are sheets of the folio, not overlays on a different grid: max-width 340px, centered, 16px padding, on a darkened veil (light `rgba(20,18,14,0.4)` / dark `rgba(0,0,0,0.55)`).

## Elevation & Depth

No shadows exist in this system, and none are wanted: the shipped CSS contains zero `box-shadow` and zero gradients. Depth is drawn, not cast — 1px sepia hairlines separate and frame, quiet tinted grounds (hors zone, retard) lift a plate within the quire, and the modal sits on a darkened veil. Hover never lifts or glows: a plate's border simply strengthens from filet to filet-fort. The stamp's −2° tilt signals a gesture, not an elevation.

### Shadow Vocabulary
None. This is a flat system by doctrine; see **The Hairline Rule** below.

### Named Rules
**The Hairline Rule.** No shadows, ever — no `box-shadow`, no glow, no gradient. Depth is 1px sépia hairlines, quiet tinted grounds, and the modal's veil. Nothing floats; everything is laid on the folio.

## Shapes

The corner language is a 2px ceiling: every box in the shipped CSS corners at exactly 2px — buttons, chips, plates, inputs, badges, stamps, the modal, the keyboard keys. The single 50% radius is the 8px status dot. Strokes follow the same discipline: container borders are 1px hairlines (filet; filet-fort for interactive elements), the stamp outline is 1.5px — the system's only heavier stroke — and the 2px strokes that do exist are lines drawn *as* lines, not container borders: the annotation's left margin rule and the 2px vert focus outline. Empty and awaiting states are dashed 1px filet-fort boxes. The native select arrow is replaced by a drawn chevron (inline SVG, filet-styled); browser chrome is themed to the folio (ocre-fond selection, thin filet-fort scrollbar, 2px vert focus ring at 2px offset).

### Named Rules
**The 2px Ceiling Rule.** Every box corners at 2px, never more — no pills, no lozenges, no bubbles. The only circle in the system is the 8px status dot.

**The Tilted-Stamp Rule.** The −2° incline and the 1.5px outline exist only on Arnaud's dated stamps. The agent's annotations stand straight behind their margin rule; a leaning annotation is a forged stamp.

## Components

State changes snap — no CSS transitions ship on any control. The only motion in the system is three step animations, each gated behind `prefers-reduced-motion: no-preference`: **feuille-entre** (page enters, 140ms `steps(2)`, 12px slide), **feuillet-pose** (modal sheet is laid down, 140ms `steps(2)`, 10px drop), **tampon-tombe** (the confirming stamp falls, 160ms `steps(2)`, scale 1.18 → 1).

### Named Rules
**The Step Rule.** Motion moves in steps, never fades: feuille-entre (140ms steps(2)), feuillet-pose (140ms steps(2)), tampon-tombe (160ms steps(2)) — all gated behind prefers-reduced-motion: no-preference. A folio page turns; nothing cross-dissolves.

### Buttons
- **Shape:** sharp-edged at the ceiling (2px radius); label 13px/600; padding 12px 16px.
- **Primary:** vert fill, papier text — Valider, OK, notation. Hover: vert-hover fill. Disabled: filet fill, graphite text.
- **Neutral (« blanc »):** plaque fill, encre text, 1px filet-fort border — Annuler, Modifier, retour. Hover inverts to encre fill, papier text.
- **Destructive:** rouge-fruit fill, papier text; hover rouge-hover.
- **« + »:** 42×42 vert square, 24px/600 glyph, on the header line.
- **Quick actions** (5 Déclarations) and keyboard keys: plaque fill on a 1px filet-fort border, hover fond vert + vert border. A chosen notation stays full encre.

### Chips
- **Style:** plaque fill, 1px filet-fort border, 2px radius, min-height 40px, 12px/500, tabular numerals.
- **State:** pressed = full encre fill, papier text. The « hors zone » chip pressed = ocre-vif fill with `--sur-ocre` ink, both modes.

### Cards / Containers
- **La plaque:** the signature card. Grid `44px / 1fr / auto`, 12px column gap, 9px 12px padding, 1px filet border, plaque ground; hover raises only the border to filet-fort. Variants: hors zone (plaque-hors ground, ocre border), retard (plaque-retard ground, rouge border). The whole plate is a stretched link target; the title stays a title.
- **Feuille d'attente:** empty/loading/error states — dashed 1px filet-fort box, plaque ground, graphite 13px/500; `role="alert"` switches it to the rouge-fruit vocabulary.
- **Modal de Déclaration:** papier sheet, max 340px, 1px filet-fort border, 16px padding, titled over a hairline; enters as feuillet-pose.
- **Observatoire panel (≥1024px):** 420px fixed column, plaque ground, its own scroll.

### Inputs / Fields
- **Style:** plaque fill, 1px filet-fort border, 2px radius, 14px text, 10px 12px padding; labels (« étiquette ») 11px/600 uppercase.
- **Focus:** 2px solid vert outline, 1px offset (global ring: 2px offset 2px). Placeholders graphite at 90%; help text 11px graphite.
- **Error:** `.erreur` — rouge-fond ground, rouge border and text, 13px/600. **Confirmation:** fond vert ground, vert border, and the falling stamp inside.

### Navigation
Sticky bottom tab bar: 1px filet-fort top rule, two equal 54px tabs, 13px/600 uppercase +0.08em, separated by a 1px filet; the current tab is vert-filled with papier text. Hidden at ≥1024px. Back links are « retour » buttons (12px/600 uppercase, 1px filet-fort, hover fond vert).

### Signature: La Plaque, Le Tampon, L'Annotation, La Miniature
- **La plaque** states the plant at a glance: the 44×44 miniature whose leaf fill carries the État, the name, the italic species, the état line (8px dot in the feuille tint + mono caps « arrosé il y a N j » + retard badges), the mono caps state word top-right, and the compact dated stamp of the last Déclaration. On the inventory, the graphite annotation appears only under the first hors-zone plate.
- **Le tampon** is Arnaud's dated gesture: 1.5px outlined box, −2°, mono caps 9px, transparent ground, inked by type — vert for arrosage, ocre for engrais, full encre for structural gestures (rempotage, taille, bouturage).
- **L'annotation** is the agent's voice: 12.5px italic graphite behind a 2px filet margin rule, opened by a mono caps kicker (« Annotation de l'agent · [date] »).
- **La miniature** is line botanical drawing, not iconography: 44×44 SVG (viewBox 48), 1.5px encre stroke, fills in `--feuille`, pot in filet-fort — one silhouette per species with a generic fallback. This is the only ink line in the system.

## Do's and Don'ts

### Do:
- **Do** carry the État in the leaf: recolor the miniature's fill via `--feuille` (vert ok, ocre-vif air sec, `#5a8fa6` air humide, `#5a7aa6` froid, `#b5762e` chaud) and pair it with the mono caps state word.
- **Do** frame every box with a 1px hairline (`--filet`) and reserve `--filet-fort` for interactive borders, links and the stamp.
- **Do** build dark as « le folio sous lampe »: luminance-translate every state color, and keep ink on ocre fills set to `--sur-ocre` in both modes.
- **Do** draw focus as a 2px vert outline and links as encre underlined in filet-fort, turning vert on hover — never the browser default.
- **Do** write labels in glossary French (Inventaire, Déclaration, État, Conseil, Boucle) — the folio speaks `CONTEXT.md`.

### Don't:
- **Don't** drop a shadow or a gradient; depth is hairlines, tinted grounds and the modal veil only.
- **Don't** round anything past 2px or into a pill; the 8px status dot is the system's only circle.
- **Don't** fade anything in or tween a control; motion is `steps(2)` only (140–160ms), always under a `prefers-reduced-motion` guard.
- **Don't** paint the resting plate: at rest it stays plaque cream. Only hors zone and retard take a quiet tinted ground — a saturated all-over state ground is the discarded v1 world (« La Ligne claire »), not this one.
- **Don't** border a box with heavy ink (the discarded 2px black trait): the only ink line is the 1.5px botanical stroke inside the SVG miniatures.
- **Don't** tilt an annotation or lean a hairline; the −2° belongs to Arnaud's stamps alone.
- **Don't** load fonts from a CDN — Commissioner and Source Code Pro ship as self-hosted woff2 beside the code (the KNAS is offline).
