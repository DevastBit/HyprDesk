# Planned Project Structure

```text
HyprDesk/
├── Cargo.toml
├── README.md
├── AGENTS.md
├── REPORT.md
├── PROJECT_STRUCTURE.md
├── docs/
│   ├── product/PRODUCT_SPEC.md
│   ├── design/UI_REFERENCE.md
│   ├── design/FLUID_GLASS_DESIGN_SYSTEM.md
│   ├── engineering/ARCHITECTURE.md
│   └── project/{ROADMAP,TASKS,AI_WORKFLOW,CONTRIBUTING}.md
├── design/
│   └── reference/home-reference.png
├── design-system/
│   ├── README.md
│   └── tokens/
├── crates/
│   ├── app/
│   ├── ui/
│   ├── core/
│   ├── hyprland/
│   ├── system/
│   ├── theme/
│   └── storage/
├── tests/
└── .github/workflows/
```

This is a planned modular structure. Create modules incrementally and keep the workspace compiling.
