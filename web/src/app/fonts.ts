// Self-hosted type (no font CDN at runtime): EB Garamond for display, headings, Read-page text,
// Latin names (italic) and small-caps labels; Atkinson Hyperlegible Next for the map's controls
// and numbers. Both OFL 1.1, variable woff2 cut into Google Fonts' latin and latin-ext subsets,
// kept in web/src/fonts/ with their licences (scripts/build-docs.sh copies them into the docs).
// next/font/local takes no per-file unicode-range, so each subset is its own call with the shared
// family name and the subset's range: the browser fetches latin-ext only for a page that uses
// one of its characters. globals.css names the families in --font-ui, --font-display and
// --font-text, followed by the upright latin call's variable, which carries next/font's
// metric-matched fallback (Turbopack names the variable's family after the export, not after
// the declared font-family, so the variable alone would miss the real faces).
import localFont from "next/font/local";

// next/font only takes literal options, so the unicode ranges (Google Fonts css2 API, latin and
// latin-ext, 2026-11-20) are written out in each call.
// Only the upright latin files are preloaded (the first paint needs them); italics and
// latin-ext load on demand.
export const atkinson = localFont({
  src: [{ path: "../fonts/atkinson-hyperlegible-next-latin.woff2", weight: "200 800", style: "normal" }],
  declarations: [
    { prop: "font-family", value: "Atkinson Hyperlegible Next" },
    { prop: "unicode-range", value: "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD" },
  ],
  display: "swap",
  variable: "--font-atkinson",
  adjustFontFallback: "Arial",
});

export const atkinsonItalic = localFont({
  src: [{ path: "../fonts/atkinson-hyperlegible-next-italic-latin.woff2", weight: "200 800", style: "italic" }],
  declarations: [
    { prop: "font-family", value: "Atkinson Hyperlegible Next" },
    { prop: "unicode-range", value: "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD" },
  ],
  display: "swap",
  variable: "--font-atkinson-italic",
  preload: false,
  adjustFontFallback: false,
});

export const atkinsonExt = localFont({
  src: [{ path: "../fonts/atkinson-hyperlegible-next-latin-ext.woff2", weight: "200 800", style: "normal" }],
  declarations: [
    { prop: "font-family", value: "Atkinson Hyperlegible Next" },
    { prop: "unicode-range", value: "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF" },
  ],
  display: "swap",
  variable: "--font-atkinson-ext",
  preload: false,
  adjustFontFallback: false,
});

export const atkinsonItalicExt = localFont({
  src: [{ path: "../fonts/atkinson-hyperlegible-next-italic-latin-ext.woff2", weight: "200 800", style: "italic" }],
  declarations: [
    { prop: "font-family", value: "Atkinson Hyperlegible Next" },
    { prop: "unicode-range", value: "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF" },
  ],
  display: "swap",
  variable: "--font-atkinson-italic-ext",
  preload: false,
  adjustFontFallback: false,
});

export const garamond = localFont({
  src: [{ path: "../fonts/eb-garamond-latin.woff2", weight: "400 800", style: "normal" }],
  declarations: [
    { prop: "font-family", value: "EB Garamond" },
    { prop: "unicode-range", value: "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD" },
  ],
  display: "swap",
  variable: "--font-garamond",
  adjustFontFallback: "Times New Roman",
});

export const garamondItalic = localFont({
  src: [{ path: "../fonts/eb-garamond-italic-latin.woff2", weight: "400 800", style: "italic" }],
  declarations: [
    { prop: "font-family", value: "EB Garamond" },
    { prop: "unicode-range", value: "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD" },
  ],
  display: "swap",
  variable: "--font-garamond-italic",
  preload: false,
  adjustFontFallback: false,
});

export const garamondExt = localFont({
  src: [{ path: "../fonts/eb-garamond-latin-ext.woff2", weight: "400 800", style: "normal" }],
  declarations: [
    { prop: "font-family", value: "EB Garamond" },
    { prop: "unicode-range", value: "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF" },
  ],
  display: "swap",
  variable: "--font-garamond-ext",
  preload: false,
  adjustFontFallback: false,
});

export const garamondItalicExt = localFont({
  src: [{ path: "../fonts/eb-garamond-italic-latin-ext.woff2", weight: "400 800", style: "italic" }],
  declarations: [
    { prop: "font-family", value: "EB Garamond" },
    { prop: "unicode-range", value: "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF" },
  ],
  display: "swap",
  variable: "--font-garamond-italic-ext",
  preload: false,
  adjustFontFallback: false,
});

/** Classes for <html>: every subset's @font-face is emitted, and the variables are defined. */
export const fontVariables = [
  atkinson,
  atkinsonItalic,
  atkinsonExt,
  atkinsonItalicExt,
  garamond,
  garamondItalic,
  garamondExt,
  garamondItalicExt,
].map((f) => f.variable).join(" ");
