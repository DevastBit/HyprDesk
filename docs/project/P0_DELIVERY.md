# P0 UI Foundation Delivery

## Scope completed in source
- GTK4 application shell with Home and functional sidebar navigation via GTK Stack/StackSidebar.
- Dark and light Fluid Glass styles, bundled in a GResource and loaded without relying on the current working directory.
- Theme button and Theme Studio toggle both switch actual CSS; selected theme is persisted at `$XDG_CONFIG_HOME/hyprdesk/theme` (or `~/.config/hyprdesk/theme`).
- Home overview cards and pages for Theme Studio, Window Studio, Keybinds, Workspaces and Settings.
- Honest Hyprland session detection via `HYPRLAND_INSTANCE_SIGNATURE`; future system integrations are explicitly labeled pending, not simulated.
- FluidWin GTK4 adaptation notes remain documented.

## Build dependencies
Arch Linux:
```sh
sudo pacman -S --needed rust gtk4 pkgconf glib2
cargo run
```
`glib-compile-resources` (provided by glib2) is required by build.rs to generate the bundled resource file.

## Validation status
Source and resource definitions have been committed. This remote editing environment does not provide the target user's Arch/Hyprland desktop, so no local cargo build, GTK runtime launch, screenshot comparison, or warning audit is claimed here.

## Remaining external design input
Task T005 requires the exact approved Home reference image to be stored in `docs/design/reference/` and compared. The current repository fetch exposed no image asset, so pixel-exact matching cannot honestly be marked done until that image is available.
