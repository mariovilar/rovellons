import { THEME_STORAGE_KEY } from "@/app/theme";

// For the global error page, which replaces the root layout and so runs without next-themes
// (ThemeProvider): apply the reader's stored choice ("light" or "dark", the key the toggle and
// the docs share), else the system's scheme, the way next-themes' own script would. Storage may
// be blocked (private windows, blocked site data): then the system's scheme.
export function applyStoredTheme(): void {
  let stored: string | null = null;
  try {
    stored = window.localStorage.getItem(THEME_STORAGE_KEY);
  } catch {
    stored = null;
  }
  const systemDark =
    typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const theme = stored === "light" || stored === "dark" ? stored : systemDark ? "dark" : "light";
  const root = document.documentElement;
  root.dataset.theme = theme;
  root.style.colorScheme = theme;
}
