# FluidWin-Inspired GTK4 UI Implementation

## Reference repository
- FluidWin upstream: https://github.com/clooudfn/FluidWin
- Current source branch inspected: main (FluidWin 2.0.0 announcement; source is C++/Win32/D2D/D3D11).
- License: MIT.
- GTK baseline: GTK 4.24 stable series as of 2026-12-18; GTK 4.25 is development snapshot, not the stable target. GTK 4.24 has fractional scaling and GDK frame-clock improvements. Sources: GTK upstream release tags and Fedora package overview.
- Rust binding: gtk4 crate 0.10; target system GTK4 4.20+ for selected feature gate, compatible with current Arch GTK 4.24.

## Visual translation
FluidWin does not define one fixed global palette. It supports system light/dark appearance and customizable glass tint. HyprDesk's initial dark palette adapts its visual language:
- Deep graphite canvas (#111318) and layered dark surfaces.
- Subtle cool lavender/blue tint with a restrained aqua accent.
- Low-opacity glass panels, fine light borders, inner highlight, soft shadow.
- Rounded card geometry and quiet hover state.
- High-contrast text with subdued secondary labels.

## Native GTK4 mapping
- GTK4 widgets and CSS build the layout and surfaces.
- Use alpha colors, gradients, borders, inset highlight, shadow; GTK CSS alone does not create true optical refraction or live backdrop blur.
- On Hyprland, compositor blur depends on GTK surface blur-region declaration and Hyprland config. GTK 4.24 may need a CSS `backdrop-filter: blur(20 px)` rule to request blur; verify with user's compositor and renderer before promising blur. Keep a transparent/opaque fallback.
- Avoid a permanent full-window shader or unnecessary GPU render loop; preserve FluidWin's performance-conscious intent.
- Motion should be brief, subtle, and reduced-motion aware; do not fake window-manager animation effects in a normal GTK app.

## Initial UI milestone
This is a functional GTK4 desktop window with sidebar, hero, overview cards, quick-control cards, theme toggle affordance, and Fluid Glass styling. System integrations and navigation actions remain future tasks; don't represent cards as live telemetry until adapters are implemented.

## Build
```bash
sudo pacman -S --needed rust gtk4 pkgconf
cargo run
```

If GTK CSS file path isn't found when launched outside the repository root, the next iteration should embed it with GResource or resolve it relative to the executable.
