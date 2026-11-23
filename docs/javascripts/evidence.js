// Evidence labels as chips. The docs write each label as inline code, e.g. `[PR-FT]`
// (docs/research/evidence-levels.md); this marks those code elements so extra.css can set them
// as small-caps chips. Labels with a detail (`[INF: …]`) stay plain code. The brackets stay in
// the text (hidden from view, kept for copy and search). The meanings in the tooltips are
// shortened from the table in evidence-levels.md.
(function () {
  "use strict";

  var MEANING = {
    "PR-FT": "Peer-reviewed article, read in full text",
    "PR-SUPP": "Peer-reviewed supplementary material, read",
    "PR-ABS": "Peer-reviewed article, abstract or metadata only",
    THESIS: "Thesis or research report, not peer-reviewed as such",
    INST: "Statement by an institution or a named researcher, no study cited",
    GUIDE: "Field guide, flora, mycological website or dictionary",
    ANEC: "Anecdote: pickers, press without a source, folk knowledge",
    DATA: "Direct query of a database",
    INF: "Our own inference or calculation, never a published finding",
  };
  var LABEL = /^\[(PR-FT|PR-SUPP|PR-ABS|THESIS|INST|GUIDE|ANEC|DATA|INF)\]$/;

  function bracket(text) {
    var span = document.createElement("span");
    span.className = "rv-evidence__bracket";
    span.textContent = text;
    return span;
  }

  function mark(root) {
    var codes = root.querySelectorAll(".md-typeset code:not(.rv-evidence)");
    for (var i = 0; i < codes.length; i++) {
      var code = codes[i];
      // Inline code only: code blocks live in a <pre>.
      if (code.parentElement && code.parentElement.closest("pre")) continue;
      var match = LABEL.exec(code.textContent.trim());
      if (!match) continue;
      var label = match[1];
      code.classList.add("rv-evidence");
      code.setAttribute("data-evidence", label);
      code.setAttribute("title", MEANING[label]);
      code.textContent = "";
      code.appendChild(bracket("["));
      code.appendChild(document.createTextNode(label));
      code.appendChild(bracket("]"));
    }
  }

  // Material's instant navigation is off, so each page is a full load; with it on, Material's
  // document$ observable re-runs this after every page swap.
  if (window.document$ && typeof window.document$.subscribe === "function") {
    window.document$.subscribe(function () {
      mark(document);
    });
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      mark(document);
    });
  } else {
    mark(document);
  }
})();
