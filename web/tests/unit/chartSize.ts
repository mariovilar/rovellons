import { vi } from "vitest";

// jsdom lays nothing out, so every box measures 0 x 0 and Recharts' ResponsiveContainer (inside
// shadcn's ChartContainer) draws nothing. Give elements the season chart's box instead: 320 px
// wide, 200 px tall. Call it in a beforeEach; vi.restoreAllMocks() or the next spy undoes it.
export function sizeCharts(width = 320, height = 200) {
  return vi
    .spyOn(HTMLElement.prototype, "getBoundingClientRect")
    .mockImplementation(() => DOMRect.fromRect({ x: 0, y: 0, width, height }));
}
