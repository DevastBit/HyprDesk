# Design System

The design system is the shared source of truth for HyprDesk UI styling.

- Store semantic color, spacing, radius, typography, shadow and motion tokens in `tokens/`.
- Provide light and dark token sets.
- Map tokens to GPUI Kit semantic theme values and reusable style helpers.
- Components must use shared tokens rather than independent hardcoded values.
- Prefer restrained, performant glass effects and provide opaque fallbacks.
- Keep text contrast and keyboard/focus states accessible.
