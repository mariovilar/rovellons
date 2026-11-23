// The light/dark toggle (next-themes, shadcn's documented setup for Next.js): follows the system
// until the reader chooses, then remembers light or dark under the key the docs share
// (docs/overrides/partials/theme-sync.html).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { THEME_COLOR, THEME_STORAGE_KEY } from "@/app/theme";
import { ca } from "@/strings/ca";

const nav = vi.hoisted(() => ({ pathname: "/sobre" }));
vi.mock("next/navigation", () => ({ usePathname: () => nav.pathname }));

import SiteNav from "@/ui/SiteNav";
import ThemeProvider from "@/ui/ThemeProvider";
import ThemeToggle from "@/ui/ThemeToggle";

const DARK_QUERY = "(prefers-color-scheme: dark)";

/** A matchMedia stand-in whose dark-scheme answer the test sets and can flip live. */
const system = { dark: false, listeners: new Set<(e: { matches: boolean }) => void>() };
function matchMedia(query: string) {
  const isDark = query === DARK_QUERY;
  return {
    get matches() {
      return isDark ? system.dark : false;
    },
    media: query,
    onchange: null,
    addListener: (fn: (e: { matches: boolean }) => void) => isDark && system.listeners.add(fn),
    removeListener: (fn: (e: { matches: boolean }) => void) => system.listeners.delete(fn),
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  };
}

function setSystemDark(dark: boolean) {
  system.dark = dark;
  for (const fn of system.listeners) fn({ matches: dark });
}

function toggle(): HTMLElement {
  return screen.getByRole("button", { name: /mode (fosc|clar)/ });
}

beforeEach(() => {
  system.dark = false;
  system.listeners.clear();
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
  document.documentElement.style.colorScheme = "";
  vi.stubGlobal("matchMedia", vi.fn(matchMedia));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  document.head.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.remove());
});

describe("ThemeToggle", () => {
  it("follows a light system until chosen: names the action, a real button", () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    const button = screen.getByRole("button", { name: ca.theme.toDark });
    expect(button.tagName).toBe("BUTTON");
    expect(button.getAttribute("type") ?? "submit").not.toBe("submit");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
  });

  it("follows a dark system until chosen", () => {
    system.dark = true;
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    expect(toggle().getAttribute("aria-label")).toBe(ca.theme.toLight);
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("switches to dark on click, flips its label and remembers the choice", () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    fireEvent.click(toggle());
    expect(toggle().getAttribute("aria-label")).toBe(ca.theme.toLight);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");

    fireEvent.click(toggle());
    expect(toggle().getAttribute("aria-label")).toBe(ca.theme.toDark);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });

  it("keeps a stored light choice on a dark system, and stops following the system", () => {
    system.dark = true;
    localStorage.setItem(THEME_STORAGE_KEY, "light");
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    expect(toggle().getAttribute("aria-label")).toBe(ca.theme.toDark);
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    act(() => setSystemDark(false));
    act(() => setSystemDark(true));
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });

  it("follows the system live while nothing is stored", () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    act(() => setSystemDark(true));
    expect(toggle().getAttribute("aria-label")).toBe(ca.theme.toLight);
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("takes a choice made in the docs in another tab (storage event)", () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    act(() => {
      localStorage.setItem(THEME_STORAGE_KEY, "dark");
      window.dispatchEvent(new StorageEvent("storage", { key: THEME_STORAGE_KEY, newValue: "dark" }));
    });
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
  });

  it("colours the browser bar with the chosen scheme's background", () => {
    for (const media of ["(prefers-color-scheme: light)", DARK_QUERY]) {
      const meta = document.createElement("meta");
      meta.name = "theme-color";
      meta.media = media;
      document.head.append(meta);
    }
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );
    const metas = () => [...document.head.querySelectorAll('meta[name="theme-color"]')].map((m) => m.getAttribute("content"));
    expect(metas()).toEqual([THEME_COLOR.light, THEME_COLOR.light]);
    fireEvent.click(toggle());
    expect(metas()).toEqual([THEME_COLOR.dark, THEME_COLOR.dark]);
  });

  it("renders the static HTML with the light label (the theme is unknown until mounted)", () => {
    const html = renderToStaticMarkup(<ThemeToggle />);
    expect(html).toContain(`aria-label="${ca.theme.toDark}"`);
    expect(html).toContain("data-theme-toggle");
  });
});

describe("SiteNav with the toggle", () => {
  it("puts the toggle in the header row, beside the menu button", () => {
    render(
      <ThemeProvider>
        <SiteNav />
      </ThemeProvider>,
    );
    const header = screen.getByRole("banner");
    expect(within(header).getAllByRole("button", { name: ca.theme.toDark })).toHaveLength(1);
  });

  it("keeps the toggle in the menu sheet's header row, where it was", () => {
    render(
      <ThemeProvider>
        <SiteNav />
      </ThemeProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: ca.nav.menuOpen }));
    const sheet = screen.getByRole("dialog");
    fireEvent.click(within(sheet).getByRole("button", { name: ca.theme.toDark }));
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(within(sheet).getByRole("button", { name: ca.theme.toLight })).toBeTruthy();
  });
});
