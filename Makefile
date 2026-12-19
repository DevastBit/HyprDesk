.PHONY: deps check test build run clean fmt fmt-check lint

deps:
	bash ./scripts/install-arch-deps.sh

check:
	cargo check --workspace

test:
	cargo test --workspace

fmt:
	cargo fmt --all

fmt-check:
	cargo fmt --all -- --check

lint:
	cargo clippy --workspace --all-targets -- -D warnings

build:
	bash ./build.sh

run:
	bash ./scripts/run.sh

clean:
	cargo clean
