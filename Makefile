.PHONY: deps check build run clean fmt fmt-check lint

deps:
	./scripts/install-arch-deps.sh

check:
	cargo check

fmt:
	cargo fmt

fmt-check:
	cargo fmt --all -- --check

lint:
	cargo clippy --all-targets --all-features -- -D warnings

build:
	bash ./build.sh

run:
	cargo run

clean:
	cargo clean
