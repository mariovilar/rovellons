// The global error page replaces the root layout, so next-themes does not run there: it applies
// the reader's stored scheme itself, else the system's (src/ui/storedTheme.ts).
import { afterEach, describe, expect, it, vi } from "vitest";
import { THEME_STORAGE_KEY } from "@/app/theme";
import { applyStoredTheme } from "@/ui/storedTheme";

function systemDark(dark: boolean) {
  vi.stubGlobal(
    "matchMedia",
    (query: string) => ({ matches: dark && query === "(prefers-color-scheme: dark)", media: query }),
  );
}

afterEach(() => {
  localStorage.clear();
  vi.unstubAllGlobals();
  delete document.documentElement.dataset.theme;
  document.documentElement.style.colorScheme = "";
});

describe("applyStoredTheme", () => {
  it("applies the stored choice over the system's scheme", () => {
    systemDark(false);
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    applyStoredTheme();
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");
  });

  it("falls back to the system's scheme when nothing (or nonsense) is stored", () => {
    systemDark(true);
    localStorage.setItem(THEME_STORAGE_KEY, "system");
    applyStoredTheme();
    expect(document.documentElement.dataset.theme).toBe("dark");
    systemDark(false);
    localStorage.clear();
    applyStoredTheme();
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("survives blocked storage", () => {
    systemDark(true);
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    applyStoredTheme();
    expect(document.documentElement.dataset.theme).toBe("dark");
    vi.restoreAllMocks();
  });
});
