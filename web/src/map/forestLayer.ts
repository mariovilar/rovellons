// The conifer forest inside each hexagon (ADR-0026). The bundle carries a few PNG images whose
// pixels hold a cell index: v = R·256 + G, 0 = no conifer forest, v > 0 = forest inside the cell
// of cells.json index v − 1 (contract: manifest.forest_layer). Each week the map builds a small
// palette, one RGBA per cell (its band colour at the scheme's band opacity), and ForestLayer
// colours every pixel from it on the GPU, so a week change rewrites the palette, not the images.
import type { Texture } from "@luma.gl/core";
import { BitmapLayer } from "@deck.gl/layers";
import type { HexDatum } from "./layers";
import { hexToRgb, MAP_COLOURS, type Scheme } from "./palette";

/** Palette width in slots; the height grows with the number of cells. */
export const PALETTE_WIDTH = 64;

export interface ForestPalette {
  /** RGBA bytes, PALETTE_WIDTH × height slots; slot v is the colour of pixel value v. */
  data: Uint8Array;
  width: number;
  height: number;
}

/**
 * The week's palette: slot idx + 1 holds cell idx's band colour at the scheme's band opacity.
 * Outside-AOA cells and unused slots are transparent (outside cells keep their own hexagon fill).
 */
export function forestPalette(data: readonly HexDatum[], nCells: number, scheme: Scheme): ForestPalette {
  const height = Math.max(1, Math.ceil((nCells + 1) / PALETTE_WIDTH));
  const out = new Uint8Array(PALETTE_WIDTH * height * 4);
  const m = MAP_COLOURS[scheme];
  const ramp = m.ramp.map(hexToRgb);
  const alpha = Math.round(m.bandOpacity * 255);
  for (const d of data) {
    if (d.outside || d.idx < 0 || d.idx >= nCells) continue;
    const o = (d.idx + 1) * 4;
    const [r, g, b] = ramp[d.band];
    out[o] = r;
    out[o + 1] = g;
    out[o + 2] = b;
    out[o + 3] = alpha;
  }
  return { data: out, width: PALETTE_WIDTH, height };
}

// The palette as a shader module: its texture reaches the shader as a binding, as BitmapLayer's
// own image does through its `bitmap` module.
const paletteModule = {
  name: "forestPalette",
  fs: "uniform sampler2D paletteTexture;\n",
  uniformTypes: {},
};

// Runs after BitmapLayer has sampled the image (nearest, no mipmaps: indexes must not blend).
const FILTER_COLOR = `\
  float v = floor(color.r * 255.0 + 0.5) * 256.0 + floor(color.g * 255.0 + 0.5);
  if (v < 0.5) discard;
  ivec2 paletteSize = textureSize(paletteTexture, 0);
  vec2 slot = vec2(mod(v, float(paletteSize.x)), floor(v / float(paletteSize.x)));
  vec4 cellColour = texture(paletteTexture, (slot + 0.5) / vec2(paletteSize));
  if (cellColour.a < 0.004) discard;
  color = vec4(cellColour.rgb, cellColour.a * layer.opacity);
`;

/** Nearest sampling of the index images: a blended index would name another cell. */
export const INDEX_TEXTURE_PARAMETERS = {
  minFilter: "nearest",
  magFilter: "nearest",
  mipmapFilter: "none",
  addressModeU: "clamp-to-edge",
  addressModeV: "clamp-to-edge",
} as const;

/** One forest image, coloured per cell from `palette`. */
export class ForestLayer extends BitmapLayer<{ palette: ForestPalette }> {
  static layerName = "ForestLayer";
  static defaultProps = {
    ...BitmapLayer.defaultProps,
    palette: { type: "object", value: null, compare: true },
  };

  declare state: BitmapLayer["state"] & { paletteTexture?: Texture };

  getShaders() {
    const shaders = super.getShaders();
    return {
      ...shaders,
      modules: [...shaders.modules, paletteModule],
      inject: { ...shaders.inject, "fs:DECKGL_FILTER_COLOR": FILTER_COLOR },
    };
  }

  // deck.gl types updateState's argument by `this`; a subclass cannot name that type, so the
  // argument is passed through untyped.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  updateState(params: any) {
    super.updateState(params);
    const p = this.props.palette;
    const old = (params.oldProps as { palette?: ForestPalette }).palette;
    if (p !== old || !this.state.paletteTexture) {
      this.state.paletteTexture?.destroy();
      this.setState({
        paletteTexture: p
          ? this.context.device.createTexture({
              id: `${this.props.id}-palette`,
              data: p.data,
              width: p.width,
              height: p.height,
              format: "rgba8unorm",
              mipLevels: 1,
              sampler: { minFilter: "nearest", magFilter: "nearest", mipmapFilter: "none" },
            })
          : undefined,
      });
    }
  }

  finalizeState(context: Parameters<BitmapLayer["finalizeState"]>[0]) {
    this.state.paletteTexture?.destroy();
    super.finalizeState(context);
  }

  draw(opts: Parameters<BitmapLayer["draw"]>[0]) {
    const { model, paletteTexture } = this.state;
    if (!model || !paletteTexture) return;
    model.shaderInputs.setProps({ forestPalette: { paletteTexture } });
    super.draw(opts);
  }
}
