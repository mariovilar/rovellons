// Typesets the docs' formulas with KaTeX, following Material for MkDocs' KaTeX recipe
// (https://squidfunk.github.io/mkdocs-material/reference/math/#katex). pymdownx.arithmatex
// (generic mode, mkdocs.yml) leaves each formula as \( … \) or \[ … \] in a span or div with
// class "arithmatex"; auto-render turns them into KaTeX markup. KaTeX and auto-render are
// self-hosted under assets/katex/ (copied by web/scripts/build-docs.sh), never from a CDN.
//
// This script is listed before katex.min.js and auto-render.min.js in mkdocs.yml, as in the
// recipe: it only subscribes. Material's document$ emits on DOMContentLoaded, after every
// synchronous script of the page has run, so renderMathInElement exists by then. A bare
// `mkdocs build`/`mkdocs serve` has no assets/katex/, and the formulas stay as LaTeX source.
(function () {
  "use strict";

  function render() {
    if (typeof window.renderMathInElement !== "function") return;
    window.renderMathInElement(document.body, {
      // No dollar delimiters (mkdocs.yml limits arithmatex to the same two), so a "$" in
      // prose is never typeset.
      delimiters: [
        { left: "\\(", right: "\\)", display: false },
        { left: "\\[", right: "\\]", display: true },
      ],
    });
  }

  // Material's instant navigation is off (see evidence.js), so each page is a full load; with it
  // on, document$ re-runs this after every page swap.
  if (window.document$ && typeof window.document$.subscribe === "function") {
    window.document$.subscribe(render);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", render);
  } else {
    render();
  }
})();
