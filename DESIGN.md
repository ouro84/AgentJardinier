---
name: AgentJardinier
description: La Ligne claire - the app is a franco-belge comic-strip planche; every plant a panel, every Conseil a speech bubble.
colors:
  papier: "#F7F3E8"
  trait: "#1A1A1A"
  blanc: "#FFFFFF"
  vert: "#4C9F70"
  rouge: "#D64545"
  jaune: "#E9B44C"
  ciel: "#BFE3F0"
  fond-ok: "#DCEBE0"
  fond-air-sec: "#F3D9D6"
  fond-air-humide: "#D9E7EE"
  fond-froid: "#DDE6F0"
  fond-chaud: "#F6E4CB"
  fond-gel: "#CDD8EA"
  fond-canicule: "#F2D9BD"
  fond-retard: "#F5E7C6"
  feuille-air-humide: "#3D7EA6"
  feuille-froid: "#3D6EA6"
  feuille-chaud: "#C07A2E"
typography:
  cartouche:
    fontFamily: "Rubik, sans-serif"
    fontSize: "20px"
    fontWeight: 700
    letterSpacing: "3px"
  titre-section:
    fontFamily: "Rubik, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    letterSpacing: "2px"
  case-titre:
    fontFamily: "Rubik, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    letterSpacing: "1.5px"
  body:
    fontFamily: "Rubik, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
  sous-ligne:
    fontFamily: "Rubik, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    letterSpacing: "0.4px"
  latin:
    fontFamily: "Rubik, sans-serif"
    fontSize: "10px"
    fontWeight: 400
    letterSpacing: "1.5px"
rounded:
  case: "0px"
  bulle: "12px"
spacing:
  page: "12px"
  gouttiere: "10px"
  section: "14px"
components:
  case-plante:
    backgroundColor: "{colors.fond-air-sec}"
    textColor: "{colors.trait}"
    rounded: "{rounded.case}"
    padding: "10px 12px"
  bouton-action:
    backgroundColor: "{colors.jaune}"
    textColor: "{colors.trait}"
    rounded: "{rounded.case}"
    padding: "12px 16px"
  bouton-karre:
    backgroundColor: "{colors.jaune}"
    textColor: "{colors.trait}"
    size: "48px"
    rounded: "{rounded.case}"
  onglet-actif:
    backgroundColor: "{colors.jaune}"
    textColor: "{colors.trait}"
    height: "56px"
    rounded: "{rounded.case}"
  phylactere:
    backgroundColor: "{colors.blanc}"
    textColor: "{colors.trait}"
    rounded: "{rounded.bulle}"
    padding: "6px 10px"
  champ:
    backgroundColor: "{colors.blanc}"
    textColor: "{colors.trait}"
    rounded: "{rounded.case}"
    padding: "10px 12px"
---

# Design System: AgentJardinier

## Overview

**Creative North Star: "La planche de BD" — the app is a franco-belge comic-strip page: every plant a bordered panel whose flat background color IS its state, and the agent speaks in speech bubbles.**

The system refuses two category defaults at once: the soft pastel "plant app" (rounded cards, drop shadows, greenwash) and the generic dashboard. Its materials are those of the ninth art: a warm paper ground, one uniform 2px black ink line for every border, rule and botanical miniature, frank flat color fields, BD capitals with wide tracking for titles and small caps for latin names. Speech is structural, not decorative: a rounded bubble is reserved for the agent's voice (the last Conseil), never for Arnaud's own words — his Déclaration notes are quoted plain.

Depth does not exist as shadow; hierarchy comes from ink weight, flat color grounds and white gutters. One authored motion exists: a 160ms linear sideways slide when a new planche enters — a strip turn, explicitly not a fade.

**Key Characteristics:**
- The case: a 2px-trait panel whose flat ground carries the État, a hand-drawn botanical miniature recolored by that state, the name in BD capitals, the latin in small caps.
- The phylactère: white bubble, 12px radius (the only allowed radius), square tail at 45° — reserved for the agent.
- Yellow is the voice of action: primary buttons, the "+" square, the active tab. Red is out-of-zone, never decoration.
- Everything sits on paper (#F7F3E8) inside white full-bleed gutters.

## Colors

A flat strip palette: warm paper ground, one black ink, four semantic accents (state colors) plus a pale-ground family derived per État.

### Primary
- **Jaune action** (#E9B44C): the action color — primary buttons, the "+" square, the active nav tab, Sollicitation dots and flower accents. Its meaning is "act here", never "warning".
- **Trait ink** (#1A1A1A): every border, rule, miniature stroke and body text. One ink for the whole page.

### Secondary
- **Vert ok** (#4C9F70): the "ok" state accent (dots, miniature leaves).
- **Rouge hors zone** (#D64545): the air-sec accent and the destructive button. Warns, never decorates.

### Tertiary
- **Ciel fond de case** (#BFE3F0): empty/loading/error planche grounds (PlancheAttente) and the Conseil dots in activity feeds.

### Neutral
- **Papier planche** (#F7F3E8): the page ground — the sheet itself. Pinned by the surface brief; not a generic cream.
- **Blanc gouttière** (#FFFFFF): list gutters, cards, inputs, bubbles.

### Ground family (the aplat-État rule)
The case background IS the state, always pale, always from this family:
- **fond-ok** (#DCEBE0) / **fond-air-sec** (#F3D9D6) / **fond-air-humide** (#D9E7EE) / **fond-froid** (#DDE6F0) / **fond-chaud** (#F6E4CB).
Secondary badges never take a whole case ground: **fond-gel** (#CDD8EA), **fond-canicule** (#F2D9BD), **fond-retard** (#F5E7C6).

### Named Rules (optional)
**The Aplat-État Rule.** A case's background color is its computed État (one of the four contract states); gel/canicule/retard are badges inside the case, never case grounds.
**The One-Ink Rule.** Every line on any surface is the same 2px #1A1A1A — thicker borders, hairline rules, icon strokes: one weight, one ink.

## Typography

**Display & Body Font:** Rubik (self-hosted woff2, weights 400/600/700; fallback sans-serif). One face for everything — BD capitals carry titles, the same face at rest carries body.

**Character:** geometric-humanist sans that reads as BD lettering when tracked wide and caps'd, and as plain workhorse body at rest.

### Hierarchy
- **Cartouche** (700, 20px, ls 3px, uppercase): screen titles in their bordered white plate ("INVENTAIRE", "BOUCLE").
- **Titre de section** (700, 12px, ls 2px, uppercase): section headers over a 2px bottom rule ("SOURCES", "DÉCLARER").
- **Titre de case** (700, 15px, ls 1.5px, uppercase): plant names inside cases.
- **Body** (400, 14px, lh 1.45): descriptions, forms, history lines.
- **Sous-ligne** (600, 11px, ls 0.4px): the cartouche subline and status lines.
- **Latin** (400, 10px, ls 1.5px, uppercase): species names in small caps, at 0.72 opacity.

### Named Rules (optional)
**The Lettrage BD Rule.** Titles are uppercase Rubik with wide tracking — never serifed, never a second face. Small text that carries information never drops below 4.5:1 contrast.

## Layout

Mobile-first fixed frame at 390×844: page padding 12px, gouttières 10px. E2 is a fixed frame at every width — the case list scrolls inside, cartouche and bottom nav pinned (56px, split 2 tabs with a shared 2px rule). Desktop ≥1024px is ONE planche: the inventory becomes two columns of cases left, the observatory ("Boucle") a 400px vis-à-vis panel right, bottom nav hidden — both tab contents share the screen. Sections stack with 14px top margins under 2px-ruled headers. The signature navigation pattern: opening a case navigates to a new planche (fixed routes + `?id=` query param so deep links always resolve).

## Elevation & Depth

**The system is flat.** No shadows exist anywhere (the contract bans them); depth is conveyed by ink weight, flat color grounds, and white gutters between cases. The single depth device is the case hover: an inset 1px hairline that thickens the trait — ink, not shadow. Bubbles float on their square tail, not on a cast shadow.

### Named Rules (optional)
**The Zéro-Ombre Rule.** No `box-shadow` anywhere, ever; if something must lift, thicken the ink or change the aplat.

## Shapes

Rectilinear ink-frame world: radius 0 on every trait-bordered element (cases, buttons, inputs, badges, chips, nav tabs, cartouche plates). The 12px radius is reserved for bubbles (phylactères) and their 45°-rotated square tail. Miniatures are hand-drawn 2px-stroke SVGs (one per known species, one generic silhouette fallback) whose leaf fills take the État color via `--feuille`. Selects drop the native arrow for a drawn 2px chevron.

## Components

### Buttons
- **Shape:** radius 0, 2px trait border.
- **Primary (`.bouton`):** jaune ground, trait text, 700 uppercase 13px ls 1px, padding 12px 16px. Hover inverts to trait ground + jaune text; sending state disables to paper.
- **Secondary (`.bouton--blanc`):** white ground; hover inverts to trait + white.
- **Destructive (`.bouton--rouge`):** rouge ground, white text; pressed notation state inverts to trait + rouge.
- **Square (`.bouton-karre`):** 48×48 jaune, "+" at 28px/700 — the add gesture.

### Chips (filter chips)
- **Style:** 2px trait, white ground, 48px min-height, uppercase 13px/600.
- **State:** active fills jaune; the "hors zone" chip fills rouge with white text when active (`aria-pressed`).

### The case (signature component)
- **Border:** 2px trait, radius 0; hover thickens with an inset 1px hairline.
- **Background:** the pale ground family, keyed to the computed État (see Aplat-État Rule).
- **Anatomy:** 52×52 line miniature recolored by state (`--feuille`), name in case-titre caps, latin small caps, one status line (state words capitalized + "arrosé il y a N j" + retard badges), and — on the first out-of-zone case only — the agent's phylactère.
- **The phylactère:** white bubble, 2px trait, 12px radius, square tail rotated 45° at bottom-left. The agent's voice ONLY: Déclaration notes are quoted plain (« … ») at 0.75 opacity, never bubbled.

### Inputs / Fields
- **Style:** 2px trait, white ground, radius 0, padding 10px 12px; drawn chevron on selects.
- **Placeholder:** trait at 0.65 opacity (≥4.5:1) — placeholders carry inheritance information ("hérité : 40").
- **Aide lines:** 11px at 0.65 ("Vide = héritage pièce.").
- **Error / Confirmation:** full-width trait-bordered bands on fond-air-sec / fond-ok, 13px/600.

### Navigation
- **Bottom tabs (mobile):** 56px, uppercase 13px/700, papier ground, 2px rules between; active tab fills jaune (`aria-current="page"`); hidden ≥1024px.
- **Retour button:** white trait-bordered plate, uppercase 12px/700, jaune on hover.

### Badge
- **Style:** 2px trait, 1px 7px padding, uppercase 11px/600, white ground; state tints: fond-retard (retard), fond-gel (gel), fond-canicule (canicule).

## Do's and Don'ts

### Do:
- **Do** ground every case with its État color from the pale family, and recolor miniature leaves with the same state (`--feuille`).
- **Do** keep one ink: 2px #1A1A1A for all borders, rules and icon strokes.
- **Do** put only the agent's words in a phylactère; quote Arnaud's own words plainly.
- **Do** make the active state of anything an aplat (jaune for actions, rouge for hors zone), never a shadow or a glow.
- **Do** navigate as a planche change — the 160ms linear slide, respecting `prefers-reduced-motion`.

### Don't:
- **Don't** use gradients or drop shadows — the contract bans both; depth is ink and aplat.
- **Don't** round a trait-bordered element (radius 0); 12px belongs to bubbles only.
- **Don't** fade between screens; a planche turns, it does not cross-dissolve.
- **Don't** put dev jargon in the UI (no "polling", no "LLM", no issue ids) — the glossary words are the interface language.
- **Don't** add push affordances (notification bells, "send me" buttons): the UI reflects and captures; Hermes alone pushes.
- **Don't** start a section with a kicker/eyebrow label; the 2px-ruled uppercase heading carries its own weight.
