# Fluid Glass Design System

## Inspiration

Use FluidWin as design inspiration only: https://github.com/clooudfn/FluidWin. The interface remains a native GPUI application and does not depend on a web-based renderer or platform-specific Windows APIs.

## Design goals

- Restrained translucent surfaces with readable contrast.
- Layered depth: surface, subtle inner edge, soft shadow and restrained highlight.
- Consistent radii, spacing, typography, icon sizing and motion.
- Light and dark variants managed through the GPUI Kit theme system.
- Motion should be short, purposeful and reduced-motion aware where supported.
- Avoid expensive blur effects over large areas; prefer efficient GPU composition and a readable opaque fallback.

## Token groups

- Color: background, surface, elevated surface, text, muted text, accent, border, success, warning and error.
- Geometry: spacing scale, corner radii, card padding, sidebar width and control height.
- Typography: display, heading, body, label, caption and numeric.
- Effects: shadow levels, border opacity, translucency, highlight and blur budget.
- Motion: duration, easing and transition presets.

## Rules

GPUI Kit semantic theme values are the source of truth. Components must not hardcode theme colors or dimensions without a documented exception. Ensure readable contrast when transparency or blur is unavailable.


## Home reference palette implementation

The Home reference palette is shipped as a GPUI Kit theme registry set in `themes/hyprdesk-reference.json` (HyprDesk Dark and HyprDesk Light). The application loads the bundled theme set before selecting the saved mode, so the appearance toggle switches between both HyprDesk palettes instead of reverting to a generic GPUI Kit theme. The dark palette uses the owner's navy, mint, indigo and amber values; theme colors stay semantic and are shared by cards, sidebar, buttons, sliders and status indicators. The theme omits forced Space Grotesk / Inter font family declarations so missing fonts use GPUI Kit's platform fallback rather than breaking text rendering.
