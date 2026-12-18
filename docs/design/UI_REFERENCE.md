# UI Reference and Fidelity

## Source of truth
The Home screenshot supplied by the project owner on 2026-12-18 is the authoritative visual reference. Its layout must be reproduced with extremely high fidelity; do not reinterpret it as a generic dashboard.

## Asset status
The screenshot must be committed under `design/reference/` (suggested filename: `home-reference.png`). Until it is available in the repository or the active implementation workspace, pixel-by-pixel comparison is blocked. Do not claim exact visual parity without comparison evidence.

## Implementation checklist
- [ ] Identify reference canvas size, scale, and safe margins.
- [ ] Record major regions, dimensions, alignment, spacing, and hierarchy.
- [ ] Match typography, icon style, card geometry, borders, shadows, and translucency.
- [ ] Match sidebar/navigation and all visible Home components.
- [ ] Implement responsive scaling without changing the reference composition at its target size.
- [ ] Capture app screenshots at the same scale and compare iteratively.
- [ ] Verify every reference-visible control is functional or clearly disabled.

## FluidWin
FluidWin (https://github.com/clooudfn/FluidWin) is a visual inspiration source for liquid-glass/acrylic effects, depth, optical lighting, animation, and design tokens. It is not the UI layout reference and is not a GTK toolkit.
