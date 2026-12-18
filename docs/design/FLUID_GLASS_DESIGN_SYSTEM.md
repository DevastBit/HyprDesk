# Fluid Glass Design System

## Inspiration
Use FluidWin as design inspiration only: https://github.com/clooudfn/FluidWin. HyprDesk remains a native Linux GTK4 application; do not port Windows-specific APIs.

## Design goals
- Restrained translucent surfaces with readable contrast.
- Layered depth: surface, subtle inner edge, soft shadow, restrained highlight.
- Consistent radii, spacing, typography, icon sizing, and motion.
- Light and dark themes with accessible text contrast.
- Motion should be short, purposeful, and disableable/reduced when appropriate.
- Avoid expensive blur effects over large areas; prefer efficient GTK/CSS composition and degrade gracefully.

## Token groups
- Color: background, surface, elevated surface, text, muted text, accent, border, success, warning, error.
- Geometry: spacing scale, corner radii, card padding, sidebar width, control height.
- Typography: display, heading, body, label, caption, numeric.
- Effects: shadow levels, border opacity, translucency, highlight, blur budget.
- Motion: duration, easing, transition presets.

## Rules
Tokens are the source of truth. Components must not hardcode theme colors or dimensions without a documented exception. Ensure contrast and usability when transparency/blur is unavailable.
