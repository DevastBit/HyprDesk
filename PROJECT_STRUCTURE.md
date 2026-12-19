# Project Structure

```text
HyprDesk/
├── Cargo.toml
├── AGENTS.md
├── README.md
├── REPORT.md
├── PROJECT_STRUCTURE.md
├── src/
│   └── main.rs                 # GPUI Kit application shell and views
├── crates/
│   └── hyprdesk-core/          # Hyprland IPC, config safety and diagnostics
├── docs/
│   ├── design/
│   │   ├── UI_REFERENCE.md
│   │   ├── FLUID_GLASS_DESIGN_SYSTEM.md
│   │   └── GPUI_KIT_IMPLEMENTATION.md
│   ├── engineering/
│   │   ├── ARCHITECTURE.md
│   │   └── BUILDING_ARCH.md
│   └── project/
│       ├── ROADMAP.md
│       └── TASKS.md
├── scripts/
│   ├── install-arch-deps.sh
│   └── run.sh
└── .github/workflows/
    ├── build.yml
    └── ci.yml
```

The application shell is built with GPUI Kit. Hyprland IPC and configuration-safety code remains isolated in `crates/hyprdesk-core`.
