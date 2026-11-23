// The browser bar takes the ground colour of each scheme. Same values as --background in
// globals.css (light and dark); tests/unit/tokens.test.ts keeps them in step.
export const THEME_COLOR = { light: "#f6f1e6", dark: "#201811" } as const;

// The reader's light/dark choice in localStorage, "light" or "dark"; absent: follow the system.
// The docs share it (docs/overrides/partials/theme-sync.html reads and writes the same key; the
// site and /docs are one origin), so a choice made on either carries to the other.
export const THEME_STORAGE_KEY = "rovellons-theme";
