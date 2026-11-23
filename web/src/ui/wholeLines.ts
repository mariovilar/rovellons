// The key's notes show whole lines only (finish review: on a quiet week at 390x844 the share note
// once faded half-visible over the season strip). When the notes need more room than the week
// panel leaves, their viewport ends under the last line that fits whole, or shows none, and a
// sepia hairline marks the edge (WeekSlider).

const EPS = 0.5;

/**
 * The tallest viewport height, at most `avail`, that cuts no box: 0 or the bottom of a box such
 * that no other box straddles it. Boxes are line fragments of text and atomic inline boxes
 * (swatches, buttons), in the viewport's content coordinates.
 */
export function wholeLinesHeight(lines: readonly { top: number; bottom: number }[], avail: number): number {
  let best = 0;
  for (const { bottom: cut } of lines) {
    if (cut > avail + EPS || cut <= best) continue;
    if (lines.every((b) => b.bottom <= cut + EPS || b.top >= cut - EPS)) best = cut;
  }
  return best;
}

/**
 * The line fragments of the text and the boxes never cut (list entries, swatches, buttons) inside
 * `el`, relative to its content top.
 */
export function lineBoxes(el: HTMLElement): { top: number; bottom: number }[] {
  const origin = el.getBoundingClientRect().top - el.scrollTop;
  const out: { top: number; bottom: number }[] = [];
  const add = (r: DOMRect) => {
    if (r.width > 1 && r.height > 1) out.push({ top: r.top - origin, bottom: r.bottom - origin });
  };
  const range = document.createRange();
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!n.textContent?.trim()) continue;
    range.selectNodeContents(n);
    // (A DOM without layout, as in unit tests, has no line boxes.)
    if (typeof range.getClientRects === "function") for (const r of range.getClientRects()) add(r);
  }
  // A list entry is one box: its swatch chip is taller than its text line.
  for (const atom of el.querySelectorAll("li, svg, button")) add(atom.getBoundingClientRect());
  return out;
}

/**
 * Fits the notes' viewport `el` into `avail` px: unbounded when its content fits (returns false);
 * otherwise (returns true) capped under the last whole line. Capped to nothing, it is also made
 * `inert` and hidden from assistive technology, so its link and toggle never take the focus or
 * get read inside a 0 px box (code review of the fix wave).
 */
export function fitNotes(el: HTMLElement, avail: number): boolean {
  const over = el.scrollHeight > avail + 1;
  const height = over ? wholeLinesHeight(lineBoxes(el), avail) : null;
  el.style.maxHeight = height === null ? "" : `${height}px`;
  const folded = height === 0;
  el.toggleAttribute("inert", folded);
  if (folded) el.setAttribute("aria-hidden", "true");
  else el.removeAttribute("aria-hidden");
  return over;
}
