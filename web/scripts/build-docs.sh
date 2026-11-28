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

# KaTeX for the docs' formulas (mkdocs.yml: pymdownx.arithmatex + docs/javascripts/katex.js),
# self-hosted from the npm devDependency with its MIT licence: no math CDN. Only the woff2
# fonts are copied; katex.min.css lists woff2 first, so browsers never ask for the others.
KATEX="web/node_modules/katex"
if [ ! -f "$KATEX/dist/katex.min.js" ]; then
  echo "error: $KATEX missing; run npm install (or npm ci) in web/ first" >&2
  exit 1
fi
mkdir -p web/out/docs/assets/katex/contrib web/out/docs/assets/katex/fonts
cp "$KATEX/dist/katex.min.js" "$KATEX/dist/katex.min.css" "$KATEX/LICENSE" web/out/docs/assets/katex/
cp "$KATEX/dist/contrib/auto-render.min.js" web/out/docs/assets/katex/contrib/
cp "$KATEX"/dist/fonts/*.woff2 web/out/docs/assets/katex/fonts/

# No font or script CDN anywhere in the published site (privacy: no third-party requests beyond
# the basemap tiles): neither Next nor MkDocs may reference Google Fonts, and the docs may not
# load KaTeX (or anything else) from a public CDN.
if grep -rIl -e 'fonts.googleapis.com' -e 'fonts.gstatic.com' web/out; then
  echo "error: the files above reference Google Fonts; fonts must be self-hosted" >&2
  exit 1
fi
# Material's own bundle is the one exception: it names unpkg.com for two lazy loaders that never
# run here (mermaid, only on a page with a mermaid diagram, and a ResizeObserver polyfill, only
# in a browser without ResizeObserver), so its bundle.*.min.js and source map are skipped.
if grep -rIl --exclude='bundle.*.min.js' --exclude='bundle.*.min.js.map' \
  -e 'cdn.jsdelivr.net' -e 'unpkg.com' -e 'cdnjs' web/out/docs; then
  echo "error: the files above reference a public CDN; docs assets must be self-hosted" >&2
  exit 1
fi
