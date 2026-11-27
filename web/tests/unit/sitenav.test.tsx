import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ca } from "@/strings/ca";

const nav = vi.hoisted(() => ({ pathname: "/troballes" }));
vi.mock("next/navigation", () => ({ usePathname: () => nav.pathname }));

import SiteNav from "@/ui/SiteNav";

beforeEach(() => {
  nav.pathname = "/troballes";
});

afterEach(() => cleanup());

// The menu button is a shadcn SheetTrigger. Radix hides the rest of the page from assistive tech
// while the sheet is open (and sets aria-controls only then), so the tests find it by its slot.
function trigger(): HTMLElement {
  const el = document.querySelector<HTMLElement>('[data-slot="sheet-trigger"]');
  if (!el) throw new Error("no sheet trigger");
  return el;
}

function openMenu(): HTMLElement {
  const button = trigger();
  fireEvent.click(button);
  const panel = document.getElementById(button.getAttribute("aria-controls") as string);
  if (!panel) throw new Error("no panel");
  return panel;
}

describe("SiteNav", () => {
  it("links the brand home with the name and the word inici", () => {
    render(<SiteNav />);
    const home = screen.getByRole("link", { name: ca.nav.home });
    expect(home.getAttribute("href")).toBe("/");
  });

  it("marks the current route's link with aria-current, and only that one", () => {
    render(<SiteNav />);
    const finds = screen.getAllByRole("link", { name: ca.nav.finds });
    expect(finds.length).toBeGreaterThan(0);
    for (const link of finds) expect(link.getAttribute("aria-current")).toBe("page");
    for (const link of screen.getAllByRole("link", { name: ca.nav.about })) {
      expect(link.getAttribute("aria-current")).toBeNull();
    }
  });

  it("says the docs are in English, in the markup and in words", () => {
    render(<SiteNav />);
    const docs = screen.getAllByRole("link", { name: new RegExp(ca.nav.docs) });
    expect(docs.length).toBeGreaterThan(0);
    for (const link of docs) {
      expect(link.getAttribute("href")).toBe("/docs/");
      expect(link.getAttribute("hreflang")).toBe("en");
      expect(link.textContent).toContain(ca.nav.docsLang);
    }
  });

  it("opens the menu sheet with its first page link focused, and closes it on Escape", async () => {
    render(<SiteNav />);
    const button = trigger();
    expect(button.getAttribute("aria-label")).toBe(ca.nav.menuOpen);
    expect(button.getAttribute("aria-expanded")).toBe("false");

    const panel = openMenu();
    expect(button.getAttribute("aria-expanded")).toBe("true");
    expect(panel.getAttribute("role")).toBe("dialog");
    // Named for assistive tech by its (visually hidden) title.
    expect(within(panel).getByText(ca.nav.label)).toBeTruthy();
    const menu = within(panel).getByRole("navigation", { name: ca.nav.label });
    const links = within(menu).getAllByRole("link");
    expect(links.map((l) => l.getAttribute("href"))).toEqual(["/", "/sobre", "/troballes", "/docs/"]);
    await waitFor(() => expect(document.activeElement).toBe(links[0]));
    expect(within(menu).getByRole("link", { name: ca.nav.finds }).getAttribute("aria-current")).toBe("page");
    expect(within(panel).getByRole("button", { name: ca.nav.menuClose })).toBeTruthy();
    // The page behind is locked while the sheet is open.
    expect(document.body.hasAttribute("data-scroll-locked")).toBe(true);

    fireEvent.keyDown(document.activeElement as HTMLElement, { key: "Escape" });
    await waitFor(() => expect(button.getAttribute("aria-expanded")).toBe("false"));
    await waitFor(() => expect(document.activeElement).toBe(button));
    expect(document.body.hasAttribute("data-scroll-locked")).toBe(false);
  });

  it("closes with its own close button and returns focus to the menu button", async () => {
    render(<SiteNav />);
    const panel = openMenu();
    fireEvent.click(within(panel).getByRole("button", { name: ca.nav.menuClose }));
    await waitFor(() => expect(trigger().getAttribute("aria-expanded")).toBe("false"));
    await waitFor(() => expect(document.activeElement).toBe(trigger()));
  });

  it("returns focus to the menu button when the current page is chosen (no navigation follows)", async () => {
    render(<SiteNav />);
    const panel = openMenu();
    const menu = within(panel).getByRole("navigation", { name: ca.nav.label });
    fireEvent.click(within(menu).getByRole("link", { name: ca.nav.finds }));
    await waitFor(() => expect(trigger().getAttribute("aria-expanded")).toBe("false"));
    await waitFor(() => expect(document.activeElement).toBe(trigger()));
  });

  it("closes the menu when another link is chosen and when the route changes", async () => {
    const { rerender } = render(<SiteNav />);
    let panel = openMenu();
    const menu = within(panel).getByRole("navigation", { name: ca.nav.label });
    fireEvent.click(within(menu).getByRole("link", { name: ca.nav.about }));
    await waitFor(() => expect(trigger().getAttribute("aria-expanded")).toBe("false"));

    panel = openMenu();
    expect(trigger().getAttribute("aria-expanded")).toBe("true");
    // The route changes while the sheet is open: the next render closes it.
    nav.pathname = "/sobre";
    act(() => rerender(<SiteNav />));
    await waitFor(() => expect(trigger().getAttribute("aria-expanded")).toBe("false"));
    expect(panel.isConnected).toBe(false);
  });

  it("serves a no-JS row of links that marks the current page and wraps", () => {
    const html = renderToStaticMarkup(<SiteNav />);
    const noscript = html.slice(html.indexOf("<noscript>"), html.indexOf("</noscript>"));
    // The menu button and the theme toggle need JavaScript: both hidden without it.
    expect(noscript).toContain("[data-menu-button],[data-theme-toggle]{display:none");
    const current = [...noscript.matchAll(/<a [^>]*aria-current="page"[^>]*>/g)];
    expect(current).toHaveLength(1);
    expect(current[0][0]).toContain('href="/troballes"');
    // HTML attribute names are case-insensitive (React writes hrefLang).
    expect(noscript).toMatch(/hreflang="en"/i);
    // Wraps onto as many lines as it needs instead of clipping at 320 px.
    expect(noscript).toContain("flex-wrap");
    expect(noscript).not.toContain("overflow-x-auto");
    // The menu button carries the hook the no-JS style hides.
    expect(html).toMatch(/<button[^>]*data-menu-button=""/);
  });
});
