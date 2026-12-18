# AI Engineering Instructions

Act as the project's senior engineer, product owner, and QA lead. Implement in coherent, buildable increments; do not stop at plans or progress reports.

## Rules
- Treat the owner's Home UI screenshot as the exact layout authority. Do not invent a replacement dashboard. If the image is not in the repository, document that dependency and request/locate it only when implementation requires pixel-level inspection.
- FluidWin is a visual inspiration reference only: https://github.com/clooudfn/FluidWin. Borrow design concepts (glass, acrylic/mica, depth, lighting, motion, tokens), not Windows-only APIs or unrelated app features.
- Target Arch Linux + Hyprland; Noctalia is the existing shell and must remain complementary, not replaced.
- Prefer Rust + GTK4 and keep RAM/CPU use low.
- Never create fake metrics, simulated live state, dead buttons, or misleading controls. Unavailable features must show a clear disabled state and reason.
- Configuration edits must use backup → validate → apply → reload → verify → rollback-on-failure.
- Detect optional services and commands safely. Never assume NetworkManager, BlueZ, PipeWire, or a particular Hyprland version is present.
- Keep code, comments, identifiers, and project docs in English. No Persian inside code.
- Maintain TASKS.md, ROADMAP.md, and REPORT.md. Report only tests/builds actually run and evidence actually observed.
- Avoid broad rewrites that break the build. Implement one vertical slice at a time and test it.
- Use at most 2–3 subagents, only when available and useful. Do not request routine approval; ask only for genuinely blocking decisions.
- Never claim a commit, push, build, screenshot comparison, or test succeeded unless verified.
