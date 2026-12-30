#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
cargo test
cargo build --release
if command -v python3 >/dev/null; then
  python3 tests/http_smoke.py
else
  printf '%s\n' 'Python 3 assente: smoke test HTTP non eseguito.'
fi
