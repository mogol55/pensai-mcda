#!/usr/bin/env bash
# No privilege escalation; verified package layout is required.
set -euo pipefail
dir=$(cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$dir/../hardening/install.py" --target "connect" "$@"
