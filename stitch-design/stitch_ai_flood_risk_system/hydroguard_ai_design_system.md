---
name: "HydroGuard AI"
description: "A clinical, high-contrast disaster management design system pairing deep navy authority with crisp white surfaces, light blue telemetry accents, and unambiguous green/orange/red flood risk semantics."
---

## Overview

HydroGuard AI is the interface language for the **AI-Based Flood Risk Prediction and Early Warning System**. Designed for emergency operations coordinators, civil engineers, municipal hydrologists, and citizens in flood-prone basins, the system balances calm institutional authority with rapid situational scanning.

The visual direction is **Corporate / Modern Disaster Management**: crisp white cards (`#FFFFFF`) on cool alabaster-blue surfaces (`#FAF9FC` / `#F5F3F6`), anchored by deep navy navigation (`#0F294A` / `#00142F`) and sky-blue telemetry highlights (`#006398` / `#E7F2FF`). Semantic risk colors—green for Low, orange for Medium, and red for High—are reserved strictly for flood classification, alerts, and map markers so urgent signals never compete with decorative chrome.

## Colors

The palette pairs a deep navy primary (`#00142F` / `#0F294A`) with a crisp light-blue secondary (`#006398` / `#E7F2FF`) on clean white and cool-gray surfaces. Risk classification colors (green, orange, red) and data-provenance badges (Live Observation vs. Demonstration Data) sit at the top level so they remain invariant.

- **Primary (Navy):** Anchors the collapsible sidebar, primary actions, and high-emphasis headers.
- **Secondary (Light Blue):** Highlights active telemetry, chart series, interactive focus rings, and informational callouts.
- **Risk Semantics:** Green (`risk-low`), Orange (`risk-medium`), and Red (`risk-high`) always pair with an icon and text label so color is never the sole signal.

```yaml
colors:
  risk-low: "#15803D"
  on-risk-low: "#FFFFFF"
  risk-low-container: "#DCFCE7"
  on-risk-low-container: "#14532D"
  risk-medium: "#C2410C"
  on-risk-medium: "#FFFFFF"
  risk-medium-container: "#FFEDD5"
  on-risk-medium-container: "#7C2D12"
  risk-high: "#B91C1C"
  on-risk-high: "#FFFFFF"
  risk-high-container: "#FEE2E2"
  on-risk-high-container: "#7F1D1D"
  ice-tint: "#E7F2FF"
  on-ice-tint: "#004B73"
  navy-rail: "#0F294A"
  on-navy-rail: "#FFFFFF"
  navy-rail-muted: "#B0C8F1"
  light:
    primary: "#00142F"
    on-primary: "#FFFFFF"
    primary-container: "#0F294A"
    on-primary-container: "#D5E3FF"
    secondary: "#006398"
    on-secondary: "#FFFFFF"
    secondary-container: "#E7F2FF"
    on-secondary-container: "#004B73"
    tertiary: "#30476A"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#D5E3FF"
    on-tertiary-container: "#001B3B"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F5F7FA"
    on-background: "#1B1B1E"
    surface: "#F5F7FA"
    surface-dim: "#E0E2EB"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F0F4F8"
    surface-container: "#E7EDF4"
    surface-container-high: "#DCE4EE"
    surface-container-highest: "#D1DCE8"
    on-surface: "#181C22"
    surface-variant: "#E0E2EB"
    on-surface-variant: "#44474E"
    outline: "#74777F"
    outline-variant: "#C4C6CF"
    inverse-surface: "#0F294A"
    inverse-on-surface: "#F2F0F3"
    inverse-primary: "#B0C8F1"
```

## Typography

HydroGuard AI uses a three-family technical hierarchy: **Red Hat Text** for headlines and KPI figures, **Instrument Sans** for body copy, forms, and navigation, and **Source Code Pro** for timestamps, coordinates, API endpoints, and model metrics. All telemetry numbers, percentages, and table columns apply `tabular-nums`.

All icons are rendered as crisp inline **Lucide-style SVGs** (`24x24` viewBox, `stroke="currentColor"`, `stroke-width="2"`, `stroke-linecap="round"`, `stroke-linejoin="round"`). Do not load or use Material Symbols or icon fonts.

```yaml
typography:
  display-lg:
    fontFamily: "Red Hat Text"
    fontSize: 40px
    fontWeight: 700
    lineHeight: 48px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Red Hat Text"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Red Hat Text"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Red Hat Text"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.15px
  headline-sm:
    fontFamily: "Red Hat Text"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.3px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Source Code Pro"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

The application shell uses a **Collapsible Navy Sidebar** (`256px` expanded, `72px` collapsed on desktop; slide-over drawer on tablet and mobile) paired with a **Sticky Top Navigation Bar** (`64px` height) and a **12-column Fluid Content Grid** (`max-w-7xl` for editorial/landing sections, full-width fluid grid for telemetry dashboards). Spacing follows an `8px` base unit with a `4px` micro-step.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 24px
```

## Elevation & Depth

Depth is conveyed through **Tonal Layering** and **Crisp Hairline Outlines** (`1px solid outline-variant`) rather than heavy drop shadows. Cards sit on `surface-container-lowest` (`#FFFFFF`) over `surface` (`#F5F7FA`), with subtle elevation (`shadow-sm`) reserved for interactive popovers, dropdowns, and the floating map legend.

## Shapes

Corners are structured and engineering-focused: `8px` (`DEFAULT`) for inputs and buttons, `12px` (`md`) for telemetry cards and panels, and `9999px` (`full`) for risk classification pills and status indicators.

```yaml
rounded:
  sm: 6px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  full: 9999px
```

## Motion & Micro-interaction

Transitions are brisk and deterministic, honoring `prefers-reduced-motion`. Interactive controls respond within `120ms`, sidebar collapse/expand transitions run at `200ms`, and loading skeletons pulse gently without layout shift.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  panel-slide:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

Copy is **clinical, concise, and action-oriented**. Emergency guidance uses imperative verbs ("Evacuate low-lying roads", "Monitor river gauge"). Every data panel explicitly labels its provenance (`LIVE OBSERVATION` vs. `DEMO / SIMULATED`) and displays a `Last updated` timestamp. Buttons describe concrete outcomes (`Run Flood Prediction`, `View Live Dashboard`, `Export CSV`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Alert** → `@components/alert.html` — `alert-info`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`

## Do's and Don'ts

- **Do** use inline Lucide-style `<svg>` icons (`stroke="currentColor"`, `stroke-width="2"`) across all navigation items, KPI cards, and alerts.
- **Do** pair every risk color (Green = Low, Orange = Medium, Red = High) with an explicit text badge and icon.
- **Do** include clear Loading, Empty, Error, and Unavailable-Data state examples or toggles where FastAPI data is consumed, and distinguish Demonstration data from Live observations.
- **Don't** hard-code static prediction outcomes as guaranteed live results—show dynamic FastAPI-ready state bindings (`data-api-endpoint`, state switcher, or live/manual inputs).
- **Don't** use generic Tailwind color classes (`bg-blue-500`, `text-gray-700`) or arbitrary hex values; use only tokens from `tailwind.config.js`.
