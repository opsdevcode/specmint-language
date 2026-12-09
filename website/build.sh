#!/usr/bin/env bash
# Build the static Mint language docs artifact for independent deployment.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARTIFACT="$ROOT/website/artifact"

cd "$ROOT"
python3 scripts/build_docs_site.py --out "$ARTIFACT" --include-tag-snapshots
exec "$ROOT/website/check.sh"