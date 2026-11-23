// The etched cap's geometry, shared by BrandMark (header, menu), the favicon (src/app/icon.svg)
// and the docs' logo and favicon (docs/overrides/.icons/rovellons/mark.svg, docs/assets/mark.svg);
// tests/unit/primitives.test.tsx checks the shipped SVG files against it.
//
// Lactarius deliciosus seen from above and in front, as an engraving in a 32-unit box: a shallow
// funnel whose lobed margin rolls under (the underside shows as a second line with hatches), the
// zones sinking toward the depressed centre (so they are not concentric: at 16-32 px a flat set
// of rings read as a target, finish review), each zone line broken where the light falls, a
// shadow on the back wall of the central hollow, and a short, stout stem. Strokes only.

export type MarkStroke = "ink" | "hatch" | "zone0" | "zone1" | "zone2" | "zone3" | "zone4";
export interface MarkPart {
  stroke: MarkStroke;
  d: string;
  width: number;
}

const CX = 16;
const CY = 12.4; // centre of the margin's top face
const RX = 14.4;
const RY = 7.8;
const LOBES = 5;
const DROP = 3; // the rolled-under margin's depth at the front
const f = (n: number) => n.toFixed(2);

/** A point of the lobed ellipse at angle t (0 right, pi/2 front), scaled by s about (cx, cy). */
function rim(t: number, s: number, cx: number, cy: number, amp: number): [number, number] {
  const k = 1 + amp * Math.sin(LOBES * t + 0.9);
  return [cx + s * RX * k * Math.cos(t), cy + s * RY * k * Math.sin(t)];
}

const poly = (pts: [number, number][]) => `M${pts.map(([x, y]) => `${f(x)} ${f(y)}`).join("L")}`;

function arc(a0: number, a1: number, s: number, cx: number, cy: number, amp: number, n = 48): string {
  const pts: [number, number][] = [];
  for (let i = 0; i <= n; i++) pts.push(rim(a0 + ((a1 - a0) * i) / n, s, cx, cy, amp));
  return poly(pts);
}

function margin(): string {
  const pts: [number, number][] = [];
  for (let i = 0; i <= 90; i++) pts.push(rim((i / 90) * 2 * Math.PI, 1, CX, CY, 0.05));
  return `${poly(pts)}Z`;
}

/** The front half of the margin pushed down by the roll's depth: the underside's edge. */
function underside(): string {
  const pts: [number, number][] = [];
  for (let i = 0; i <= 48; i++) {
    const t = (i / 48) * Math.PI;
    const [x, y] = rim(t, 1, CX, CY, 0.05);
    pts.push([x, y + DROP * Math.sin(t) ** 0.8]);
  }
  return poly(pts);
}

/** Engraver's hatches across the rolled-under margin. */
function hatches(): string {
  const out: string[] = [];
  for (let i = 0; i <= 12; i++) {
    const t = (0.22 + i * 0.045) * Math.PI;
    const [x, y] = rim(t, 1, CX, CY, 0.05);
    out.push(`M${f(x)} ${f(y + 0.55)}L${f(x)} ${f(y + DROP * Math.sin(t) ** 0.8 - 0.45)}`);
  }
  return out.join("");
}

const STEM = "M12.4 22.2C12.6 24.8 12.3 27.2 11.8 29.2Q16 30.6 20.2 29.2C19.7 27.2 19.4 24.8 19.6 22.2";
// Zones from the margin inward ("molt baix" to "molt alt"), each centre a little lower.
const ZONES = [0.78, 0.6, 0.43, 0.28, 0.14].map((s, k) => ({
  s,
  cy: CY + [0.3, 0.6, 0.9, 1.15, 1.35][k],
  amp: 0.05 * (1 - k * 0.15),
}));
const zoneLine = (k: number) => {
  const gap = -1.35 + k * 0.18;
  return arc(gap + 0.55, gap + 2 * Math.PI, ZONES[k].s, CX, ZONES[k].cy, ZONES[k].amp);
};

/** The full etching (header, menu, docs logo): five zones, hatches, the hollow's shadow. */
export const MARK: readonly MarkPart[] = [
  { stroke: "ink", d: STEM, width: 1.1 },
  { stroke: "hatch", d: hatches(), width: 0.45 },
  { stroke: "ink", d: underside(), width: 1.1 },
  { stroke: "ink", d: margin(), width: 1.1 },
  ...[0, 1, 2, 3, 4].map((k) => ({ stroke: `zone${k}` as MarkStroke, d: zoneLine(k), width: k < 2 ? 0.95 : 1 })),
  { stroke: "ink", d: arc(Math.PI * 1.1, Math.PI * 1.9, ZONES[4].s * 0.55, CX, ZONES[4].cy - 0.1, 0), width: 0.8 },
];

/** The 16 px cut (favicons): heavier lines, three zones (bands 0, 2 and 4), no hatches. */
export const MARK_SMALL: readonly MarkPart[] = [
  { stroke: "ink", d: STEM, width: 1.7 },
  { stroke: "ink", d: underside(), width: 1.7 },
  { stroke: "ink", d: margin(), width: 1.7 },
  ...[0, 2, 4].map((k, i) => ({
    stroke: `zone${k}` as MarkStroke,
    d: arc(-1.35 + i * 0.18 + 0.55, -1.35 + i * 0.18 + 2 * Math.PI, [0.78, 0.5, 0.22][i], CX, CY + [0.3, 0.75, 1.2][i], 0.05),
    width: 1.6,
  })),
];
