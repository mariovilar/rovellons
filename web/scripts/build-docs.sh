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

# The site's self-hosted fonts (one copy, in web/src/fonts/) for the docs theme, with their
# OFL licences: the docs load them from assets/fonts/ instead of any font CDN.
mkdir -p web/out/docs/assets/fonts
cp web/src/fonts/*.woff2 web/src/fonts/OFL-*.txt web/out/docs/assets/fonts/

# No font CDN anywhere in the published site (privacy: no third-party requests beyond the
# basemap tiles): neither Next nor MkDocs may reference Google Fonts.
if grep -rIl -e 'fonts.googleapis.com' -e 'fonts.gstatic.com' web/out; then
  echo "error: the files above reference Google Fonts; fonts must be self-hosted" >&2
  exit 1
fi
