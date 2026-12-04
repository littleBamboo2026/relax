#!/usr/bin/env bash
# Start the relax server (creates and seeds data/relax.db on first run).
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -m backend.server "$@"
