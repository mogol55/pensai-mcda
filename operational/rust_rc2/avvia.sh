#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
cargo run --release -- --serve --port "${1:-8765}"
