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

<!-- impeccable:design-map -->
Name: AgentJardinier
Colors: primary: primaire #1b4332; secondary: terre #964527; tertiary: succes #15803d; neutral: surface #fbfbf9; primary: primaire-survol #24563f; primary: sur-primaire #ffffff (+24 more in the sidecar)
Fonts: Crimson Pro (display, headline, title, espece); Commissioner (body, label, parole); Source Code Pro (mesure)
Spacing: xs 4px, sm 8px, md 12px, lg 16px, xl 24px, carte 18px, carte-bureau 26px, page 16px, page-bureau 44px
Radius: sm 6px, base 10px, md 14px, lg 20px, xl 28px, pastille 999px
North Star: "Herbier & précision domotique"
Rules:
- The One Acting Green Rule. Forest green fills only what acts or what is current: the primary button, the current entry, a pressed choice, the toast, today.
- The Ink-on-Its-Ground Rule. A state hue never appears as a solid fill.
- The Botanical Serif Rule. Crimson Pro carries what belongs to the herbarium (page and card titles, plant and room names, species in true italic) and nothing else.
- The Measured-Mono Rule. Every value a Source measures or a clock dates goes to Source Code Pro 500 with tabular numerals, sentence case, no letterspacing.
- The Two Floating Things Rule. Only the Déclaration sheet and the toast float.
- The Nested Radius Rule. A child's radius is smaller than its parent's: 20px container, 10px tile, 6px control.
Elevation:
- Ombre feuille: 0 -10px 36px rgb(27 67 50 / 0.16)
- Ombre toast: 0 8px 28px rgb(27 67 50 / 0.24)
Don't:
- Don't put an eyebrow or kicker above a heading; the room or context goes in the meta line under it.
- Don't add a side stripe to a card; the Conseil card is distinguished by a 1px primaire border at 40%.
- Don't cast a shadow on a card, tile, button or chip; only the Déclaration sheet and the toast float.
- Don't paint a whole card in a state hue; state lives in pills, calendar items, rounds and the leaf.
- Don't load an icon font, a web font or a raster illustration from a CDN or remote host.
- Don't add a Déclaration type beyond the five, a control that writes to Home Assistant, or a screen element that pushes the user; the UI reflects and captures.
- Don't show dev jargon (codes, endpoints, function names, raw error messages) on screen.
Map: .impeccable/mocks/reference/stitch/
Map: CONTEXT.md
Map: ui/src/fonts/OFL.txt
Full: .impeccable/design-full.md (read a section when you need its detail)
