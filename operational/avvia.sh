#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
export PENSAI_REQUIRE_RUST=1
export PENSAI_RUST_BIN="${PENSAI_RUST_BIN:-$(pwd)/rust_rc2/target/release/pensai-mcda}"
if [[ ! -x "$PENSAI_RUST_BIN" ]]; then
  printf '%s\n' 'NO-GO: binario Rust mancante. Compilare e collaudare prima con bash collauda.sh.' >&2
  exit 2
fi
exec python3 -m pensai --audit "${PENSAI_AUDIT:-./pensai_mcda_rc3_audit.sqlite3}" serve --host 127.0.0.1 --port "${PENSAI_PORT:-8766}"
