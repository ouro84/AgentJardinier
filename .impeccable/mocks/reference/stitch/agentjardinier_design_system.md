---
name: "AgentJardinier Botanical System"
description: "Design system sobre et précis inspiré de l'herbier botanique contemporain et de la rigueur domotique."
---

## Overview

AgentJardinier allie la rigueur métrologique d'un observatoire domotique (Home Assistant) à la chaleur sereine d'un carnet de botanique d'intérieur. L'interface sert Arnaud aussi bien au pied de la plante sur mobile pour déclarer un soin en un geste qu'au bureau sur grand écran pour analyser l'équilibre climatique de chaque pièce.

Le style privilégie des surfaces minérales douces, une hiérarchie typographique éditoriale et des données télémétriques claires sans agressivité visuelle.

## Colors

La palette s'articule autour d'un vert forêt horticole profond (`primary`), d'un terracotta chaleureux évoquant les pots en terre cuite (`tertiary`), de teintes d'ambiance naturelle et de statuts précis pour les règles climatiques (air sec, froid, confort).

- **Primary :** Vert horticole profond incarnant la vitalité végétale et la structure.
- **Secondary :** Sauge minéral apaisant pour les cartes et conteneurs d'informations.
- **Tertiary :** Terracotta terre cuite pour les alertes et les actions prioritaires de soin.
- **Status :** Alertes d'état (air sec, froid) conformes aux exigences d'accessibilité.

```yaml
colors:
  accent: "#2D6A4F"
  terracotta: "#B85D3B"
  sage-tint: "#E8EFE9"
  warning: "#B45309"
  error: "#B91C1C"
  success: "#15803D"
  info: "#1D4ED8"
  light:
    primary: "#1B4332"
    on-primary: "#FFFFFF"
    secondary: "#406A55"
    on-secondary: "#FFFFFF"
    tertiary: "#964527"
    on-tertiary: "#FFFFFF"
    surface: "#FBFBF9"
    on-surface: "#1E2421"
    surface-container: "#F0F3EF"
    surface-container-high: "#E4EAE2"
    outline: "#707E75"
  dark:
    primary: "#74C69D"
    on-primary: "#082B1C"
    secondary: "#A3C9B4"
    on-secondary: "#113523"
    tertiary: "#F49774"
    on-tertiary: "#48180A"
    surface: "#131715"
    on-surface: "#E1E6E2"
    surface-container: "#1B221E"
    surface-container-high: "#232D28"
    outline: "#8B9990"
```

## Typography

Le système utilise **Crimson Pro** pour les titres botaniques élégants et évocateurs, combiné à **Commissioner** pour la lisibilité fonctionnelle sur mobile et grand écran, et **Source Code Pro** pour l'affichage précis des mesures météo et états domotiques.

```yaml
typography:
  display-lg:
    fontFamily: "Crimson Pro"
    fontSize: 40px
    fontWeight: 600
    lineHeight: 48px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Crimson Pro"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Crimson Pro"
    fontSize: 32px
    fontWeight: 600
    lineHeight: 40px
    letterSpacing: -0.25px
  headline-lg-mobile:
    fontFamily: "Crimson Pro"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: 0px
  headline-md:
    fontFamily: "Crimson Pro"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: 0px
  headline-sm:
    fontFamily: "Commissioner"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Commissioner"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Commissioner"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Commissioner"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Commissioner"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Commissioner"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Commissioner"
    fontSize: 11px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.3px
  code-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

L'application repose sur un système adaptatif :
- **Mobile (< 768px)** : Navigation basse fixe (Bottom Nav), pleine largeur avec marges de 16px, composants tactiles généreux d'au moins 48px de hauteur, modal/bottom-sheet pour la déclaration rapide.
- **Desktop (>= 1024px)** : Sidebar latérale permanente de 260px, contenu centré (max-width 1280px) en grille multi-colonnes, tableaux de bord côte-à-côte.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 20px
```

## Elevation & Depth

La hiérarchie repose sur des plans de surface subtils (`surface-container`) délimités par des bordures douces minérales (`outline/15`) plutôt que des ombres portées lourdes. Sur mobile, les tiroirs de déclaration (bottom-sheets) utilisent une ombre douce diffuse naturelle teintée de vert sombre.

## Shapes

Formes douces rappelant les formes organiques des feuilles et la céramique soignée.

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 14px
  lg: 20px
  xl: 28px
  full: 9999px
```

## Motion & Micro-interaction

Micro-interactions feutrées et précises. La confirmation de déclaration donne un retour instantané sous le pouce sans interrompre le flux d'action.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 160ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Vocabulaire strict du glossaire** : Boucle, Source, Déclaration, État d'une plante, Conseil, Inventaire, Sollicitation, Mode dégradé. Proscrire formellement *pipeline*, *workflow*, *capteur physique*, *log utilisateur*, *statut*, *réponse*.
- **Ton** : Posé, horticole, précis et concis.
- **Étiquettes de bouton** : Des verbes d'action clairs : « Déclarer un arrosage », « Enregistrer la plante », « Ajouter à l'inventaire ».

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html`: `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html`: `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html`: `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Chip** → `@components/chip.html`: `chip-action`, `chip-input`, `chip-with-icon`
