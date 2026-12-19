# Contributing

## Development
Use the documented Rust/GPUI Kit toolchain and build/test commands from the workspace. Keep modules isolated and prefer small, reviewable changes.

## Quality gates
- Format Rust with rustfmt.
- Run clippy with warnings reviewed.
- Run unit and integration tests.
- Test optional-service absence and malformed configuration.
- Ensure all config writes are backed up, validated, atomic and recoverable.

## UI
Follow the owner-provided Home screenshot. Use GPUI Kit components and the shared theme system. Never replace missing data with fake values or leave controls inert.

## Documentation
Keep all project-facing documentation and code in English. Update task and report files with evidence-based status.
