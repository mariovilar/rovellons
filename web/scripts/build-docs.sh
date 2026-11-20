#!/usr/bin/env bash
# Build the MkDocs site from the repository's docs/ into web/out/docs/.
# Run after `next build` (which wipes web/out). SITE_URL (optional) is the site's public origin.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [ -n "${SITE_URL:-}" ]; then
  export MKDOCS_SITE_URL="${SITE_URL%/}/docs/"
else
  export MKDOCS_SITE_URL=""
fi

env -u VIRTUAL_ENV NO_MKDOCS_2_WARNING=1 \
  uv run --no-project --with-requirements docs/requirements.txt \
  mkdocs build --strict -d web/out/docs

for f in web/out/docs/index.html web/out/docs/model-card/index.html; do
  [ -f "$f" ] || { echo "error: $f missing (directory URLs)" >&2; exit 1; }
done
