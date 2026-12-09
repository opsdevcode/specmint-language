#!/usr/bin/env bash
# Verify built docs HTML still exposes OpsDevCode ecosystem navigation.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ARTIFACT="$ROOT/website/artifact"

pages=(
  "$ARTIFACT/index.html"
  "$ARTIFACT/docs/quickstart/index.html"
)

required=(
  "https://opsdevco.de"
  "https://mint.opsdevco.de"
  "All products"
  'aria-label="OpsDevCode ecosystem"'
)

missing=0
for page in "${pages[@]}"; do
  if [[ ! -f "$page" ]]; then
    echo "missing built page: $page — run website/build.sh" >&2
    missing=1
    continue
  fi
  for needle in "${required[@]}"; do
    if ! grep -Fq "$needle" "$page"; then
      echo "$page missing required fragment: $needle" >&2
      missing=1
    fi
  done
done

if [[ "$missing" -ne 0 ]]; then
  exit 1
fi

echo "website/check.sh: index and quickstart contract OK"