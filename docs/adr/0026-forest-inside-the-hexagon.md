# ADR-0026: Colour only the conifer forest inside each hexagon

- **Status**: Accepted (owner, 2026-11-30: 50 m, tint at 15%)
- **Date**: 2026-11-29; implemented 2026-11-30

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

## Decision

1. **A static forest layer, built once.**
    - From the 20 m ICGC sample, classes 221 and 225, the forest of ADR-0025.
    - Resampled to Web Mercator at **50 m**. Each forest pixel stores the index of its cell in the bundle's `cells.json` (16 bits in the red and green channels of a PNG; 0 = no forest or not a forest cell).
    - Cut into 4 × 4 images of at most 1,280 × 1,267 px: phones often cap textures at 4,096 px `[INF]`, and 3 × 3 left the central image at 509,944 bytes, over the bundle's 500,000-byte limit per image `[DATA]`. Images without forest are not written.
    - Built by the pipeline from frozen inputs and shipped in the bundle, checked like the other bundle files. It changes only with the forest mask (a new ICGC edition, ADR-0025 decision 4).
2. **Coloured in the browser, per week.**
    - A deck.gl bitmap layer with its own fragment shader reads each pixel's cell index and looks it up in a small palette texture: the band colour and opacity of each cell, or the outside-area fill.
    - A week change rewrites the palette (3,387 entries), not the image. Both schemes use their own colours (`MAP_COLOURS`).
3. **From zoom 9 on.** Below it a 50 m pixel is a fraction of a screen pixel and the pattern turns to noise; whole hexagons are drawn as before `[INF]`.
4. **What stays per hexagon:**
    - clicks and taps (the hexagon layer stays, with no visible fill);
    - the band-0 and outside-area outlines, the selected and ranked rings, the numbers;
    - **a faint tint of the band over the whole hexagon, 15%** (owner, 2026-11-30), under the forest pixels, so the cell, its edge and its non-forest part stay readable;
    - outside-area cells, which keep their own fill and are not coloured by forest.
5. **The key says it:** colour is drawn only on conifer forest; the forecast is one value for the whole cell. This keeps DESIGN.md's rule against implying a precision the model lacks.
6. **Depends on ADR-0025.** The forest pixels and the forest-cell mask must come from the same map, so this ships after ADR-0025 is accepted.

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

## Owner's choices (2026-11-30)

1. **Resolution: 50 m.**
2. **The hexagon tint: 15%.**

## Implementation (2026-11-30) `[DATA]`

| Part | What and where |
|---|---|
| Layer | `rovellons freeze forest-layer` (`forest_layer.py`) writes `pipeline/frozen/m2/forest/` and `forest_layer.json`: 14 images (2 of the 4 × 4 had no forest), 1.7 MB, the largest 260,829 bytes, 2,916,241 forest pixels; 19 s |
| PNG | 8-bit RGBA without ancillary chunks, rows unfiltered: filter 2 (Up) made the layer 2.5 MB instead of 1.8 MB (at 3 × 3) |
| Bundle | `manifest.forest_layer` (tiles, lon/lat bounds, `cells_sha256`); `bundle.write` copies the images and refuses a layer built for other forest cells (`ForestLayerStale`). A preview bundle with the 3,872 forest cells was 24 MB and valid |
| Web | `ForestLayer` (`web/src/map/forestLayer.ts`): deck.gl's bitmap layer, nearest sampling without mipmaps, and a fragment hook that reads `v = R·256 + G` and looks it up in the week's palette texture (64 slots a row); `forestPalette` builds it from the week's bands; outside cells are transparent in it |
| Key | A new entry: zoomed in, the colour covers only the conifer forest; the forecast is the same for the whole cell |
| Check | Screenshots at zooms 9–11 in both schemes on the preview bundle, no console errors; web tests 306, pipeline tests pass |

- **Order of the freezes:** after `freeze cells`, run `freeze forest-layer` and `freeze bands`; `update` stops at the bundle step while the layer is stale.
