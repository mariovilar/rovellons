# ADR-0026: Colour only the conifer forest inside each hexagon

- **Status**: Proposed
- **Date**: 2026-11-29

## Context

- **Today a cell's colour fills its whole hexagon,** about 5 km², fields and villages included ([ADR-0023](0023-live-operation.md)).
- **The owner wants only the forest coloured,** as on another public mushroom map reviewed on 2026-11-28. That map draws about 100 m squares and leaves non-forest land blank. The owner judged it worth doing (2026-11-28).
- **The forecast stays per cell.** M2 predicts one value per H3 cell and week ([M2](../modeling/m2.md)). Inside a cell, the forest pixels only show *where* the forest is, not a finer forecast `[INF]`.
- **The data is already on disk.** The ADR-0025 checks kept a 20 m sample of all classes of the ICGC land-cover map 2024 (17 MB, data root) ([ADR-0025](0025-icgc-land-cover-mask.md)). Its conifer classes, 221 and 225, are the forest of the proposed mask.

### Prototype (2026-11-29) `[DATA]`

**Setup:** forest pixels (ICGC 221 + 225) resampled from the 20 m sample to a Web Mercator grid; each forest pixel takes its H3 cell's band for the week of 2026-11-09 (the real bundle). The image was drawn over the map in place of the hexagon fills, temporarily, and photographed in both schemes; nothing was committed.

**Look:** in the Ordal–Penedès area the map shows the forest's shape in the band colours, with fields, villages and roads left on the basemap, close to the other map's look.

**Size of a whole-Catalonia layer** (bounding box of the study area; forest pixels of the 3,387 forest cells):

| Resolution | Image | Forest pixels | 1-bit mask PNG | Cell-index PNG (16-bit) |
|---|---|---|---|---|
| 100 m | 2,701 × 2,672 px | 680,947 | 0.19 MB | 0.70 MB |
| 50 m | 5,402 × 5,344 px | 2,725,475 | 0.64 MB | 2.09 MB |

## Decision (proposed)

1. **A static forest layer, built once.**
    - From the 20 m ICGC sample, classes 221 and 225, the forest of ADR-0025.
    - Resampled to Web Mercator at **50 m**. Each forest pixel stores the index of its cell in the bundle's `cells.json` (16 bits in the red and green channels of a PNG; 0 = no forest or not a forest cell).
    - Cut into 2 × 2 images of at most 2,701 px a side: phones often cap textures at 4,096 px `[INF]`.
    - Built by the pipeline from frozen inputs and shipped in the bundle, checked like the other bundle files. It changes only with the forest mask (a new ICGC edition, ADR-0025 decision 4).
2. **Coloured in the browser, per week.**
    - A deck.gl bitmap layer with its own fragment shader reads each pixel's cell index and looks it up in a small palette texture: the band colour and opacity of each cell, or the outside-area fill.
    - A week change rewrites the palette (3,387 entries), not the image. Both schemes use their own colours (`MAP_COLOURS`).
3. **What stays per hexagon:**
    - clicks and taps (the hexagon layer stays, with no visible fill);
    - the band-0 and outside-area outlines, the selected and ranked rings, the numbers;
    - **a faint tint of the band over the whole hexagon** (proposed 15%), under the forest pixels, so the cell, its edge and its non-forest part stay readable.
4. **The key says it:** colour is drawn only on conifer forest; the forecast is one value for the whole cell. This keeps DESIGN.md's rule against implying a precision the model lacks.
5. **Depends on ADR-0025.** The forest pixels and the forest-cell mask must come from the same map, so this ships after ADR-0025 is accepted.

## Consequences

- **The map shows where the conifer forest is** inside each cell, a direct help for a forager deciding where to go `[INF]`.
- **About 2.1 MB more** on the first map view, cached afterwards.
- **New code:** a pipeline step for the layer, a bundle file and its contract check, a custom shader layer in the web, tests for the palette lookup.
- **Risk of reading the pattern as a 50 m forecast.** Decision 4 and the faint hexagon tint address it.

## Alternatives considered

- **Keep whole hexagons** (status quo).
- **Pre-coloured images per week:** simple to draw, but one image set per week and scheme (about 1,600 weeks) is far too large.
- **A veil over non-forest land** in the basemap colour: static and simple, but it hides the roads and villages a forager uses to find the way.
- **Forest polygons as vector tiles:** larger, and they need a tiling tool the project does not have.
- **deck.gl's mask extension** with the forest image as the mask: its mask texture is limited in size and the bitmap's transparency may not be honoured. Not tested.
- **The ICGC WMS:** it serves pictures of the land-cover map, which cannot be coloured by band.
- **100 m instead of 50 m:** 0.7 MB instead of 2.1 MB, coarser edges when zoomed in.

## Open points for the owner

1. Resolution: 50 m (proposed) or 100 m.
2. The faint hexagon tint under the forest: yes at 15% (proposed), another level, or none (forest only, like the other map).
