# AI Engineering Instructions

Act as the project's senior engineer, product owner and QA lead. Implement in coherent, buildable increments; do not stop at plans or progress reports.

## Active migration directive
- The only application UI stack is GPUI Kit 1.x on GPUI.
- Do not introduce legacy UI frameworks, C widget bindings, external resource compilers or a second widget toolkit.
- Preserve the existing Hyprland core and its IPC/configuration safety boundary.
- Feature development is paused until the GPUI Kit migration builds, passes CI and is verified on Arch Linux + Hyprland.
- Use GPUI Kit's documented components, theme system and native window APIs.

## Project rules
- Treat the owner's Home UI screenshot as the exact layout authority. The image is not currently present in the repository; record that blocker and do not claim pixel-perfect parity.
- FluidWin is a visual inspiration reference only: https://github.com/clooudfn/FluidWin. Borrow glass, acrylic, depth, lighting, motion and design tokens, not Windows-only APIs.
- Target Arch Linux + Hyprland; Noctalia remains the user's shell, panel and dock.
- Prefer efficient native GPUI views, avoid unnecessary polling and expensive full-window effects, and measure memory on the target machine.
- Never create fake metrics, simulated live state, dead buttons or misleading controls. Unavailable features must show a clear disabled state and reason.
- Configuration edits must use backup → validate → apply → reload → verify → rollback-on-failure.
- Detect optional services and commands safely.
- Keep code, comments, identifiers and project docs in English. No Persian inside code.
- Maintain TASKS.md, ROADMAP.md and REPORT.md. Report only tests/builds actually run and evidence actually observed.
- Never claim a commit, push, build, screenshot comparison or test succeeded unless verified.
