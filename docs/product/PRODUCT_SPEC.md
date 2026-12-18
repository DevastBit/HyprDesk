# HyprDesk Product Specification

## Product
HyprDesk is a lightweight native desktop companion and configuration studio for Hyprland. It coexists with Noctalia, which remains responsible for the user's shell, panel, and dock.

## UX requirements
- Home is the primary landing page and must follow the owner-provided screenshot closely, including hierarchy, spacing, card placement, navigation, colors, and responsive behavior.
- UI should feel polished, cohesive, and fluid, with a reusable design-token system and light/dark variants.
- Every visible action must work or be explicitly disabled with a reason.
- Live data must come from real system/Hyprland sources and show unavailable/error states honestly.
- Keep startup, idle CPU, and memory footprint low.

## Planned modules
1. Home: system/Hyprland overview, active workspace/windows, theme/profile, concise status and quick actions.
2. Theme Studio: themes/palettes, light/dark, accent, supported border/gap/opacity/blur settings, import/export JSON, preview, validation, safe apply.
3. Window Studio: window rules and inspectable live window information.
4. Keybind Studio: inspect/edit keybinds, conflict checks, safe config changes.
5. Workspace Studio: workspace settings and behavior.
6. Layout Studio: supported layout and gaps/borders controls.
7. Animation Studio: supported Hyprland animation configuration.
8. Input Studio: keyboard, pointer, touchpad options where supported.
9. Control Center: audio/microphone, NetworkManager, Bluetooth/BlueZ and system controls where available.
10. App Launcher: XDG desktop entries, search, categories, favorites.
11. Profiles and Backups: profile management, backup/restore, diff, diagnostics.

## Safety and integrity
- Discover installed services and capabilities at runtime.
- Validate configuration before applying.
- Keep timestamped backups and provide rollback.
- Never overwrite unrelated config or silently discard unknown keys.
- Explain unsupported options and version-dependent behavior.

## Acceptance criteria
- The app builds from a documented clean setup.
- Home structure matches the reference rather than a generic template.
- Navigation and implemented controls perform real actions.
- Errors and missing dependencies are visible and recoverable.
- Unit/integration tests cover parsing, validation, and safe file writes.
- Docs and task status accurately reflect implementation.
