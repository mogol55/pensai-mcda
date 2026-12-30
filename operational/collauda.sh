#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
export PYTHONDONTWRITEBYTECODE=1
env -u PENSAI_RUST_BIN -u PENSAI_REQUIRE_RUST python3 -m unittest discover -s tests -v
command -v cargo >/dev/null || { echo 'NO-GO: cargo non disponibile' >&2; exit 2; }
# Il lockfile è ora fissato da CI; non rigenerarlo implicitamente.
test -f rust_rc2/Cargo.lock || { echo "NO-GO: Cargo.lock mancante" >&2; exit 2; }
cargo test --locked --all-targets --manifest-path rust_rc2/Cargo.toml
cargo build --locked --release --manifest-path rust_rc2/Cargo.toml
PENSAI_RUST_BIN="$(pwd)/rust_rc2/target/release/pensai-mcda" PENSAI_REQUIRE_RUST=1 python3 -m unittest discover -s tests -p test_rust_integration.py -v
