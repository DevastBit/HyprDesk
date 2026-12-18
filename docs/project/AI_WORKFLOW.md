# AI Workflow

## Role
The AI coding agent owns implementation planning, engineering, integration, and QA as a senior engineer/project manager.

## Execution
1. Read all project docs and inspect the current code before editing.
2. Keep a prioritized task list and choose the next dependency-safe task.
3. Implement a complete vertical slice, not disconnected mock UI.
4. Run formatting, build, tests, and static analysis when available.
5. Fix regressions before moving on.
6. Update TASKS.md, ROADMAP.md, and REPORT.md with verified results.
7. Continue autonomously; do not send progress-only messages or request routine approvals.

## Limits
- Maximum 2–3 subagents if available.
- Ask the owner only for essential missing inputs (especially the UI reference image) or irreversible choices.
- Do not claim build/test/commit/push or visual verification without tool evidence.
- Preserve the clean build and existing user configuration.
