import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ca } from "@/strings/ca";

const nav = vi.hoisted(() => ({ pathname: "/troballes" }));
vi.mock("next/navigation", () => ({ usePathname: () => nav.pathname }));

import SiteNav from "@/ui/SiteNav";

beforeEach(() => {
  nav.pathname = "/troballes";
});

afterEach(() => {
  cleanup();
  document.documentElement.style.overflow = "";
});

function menuButton(): HTMLElement {
  return screen.getByRole("button", { name: /menú/i });
}

describe("SiteNav", () => {
  it("links the brand home with the name and the word inici", () => {
    render(<SiteNav />);
    const home = screen.getByRole("link", { name: "Rovellons, inici" });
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

  it("opens the menu panel, focuses its first link, locks the page and closes on Escape", () => {
    render(<SiteNav />);
    const button = menuButton();
    expect(button.getAttribute("aria-expanded")).toBe("false");
    const panelId = button.getAttribute("aria-controls");
    expect(panelId).toBeTruthy();
    const panel = document.getElementById(panelId as string) as HTMLElement;
    expect(panel).toBeTruthy();
    expect(panel.hidden).toBe(true);

    fireEvent.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    expect(button.getAttribute("aria-label")).toBe(ca.nav.menuClose);
    expect(panel.hidden).toBe(false);
    const links = within(panel).getAllByRole("link");
    expect(links.map((l) => l.getAttribute("href"))).toEqual(["/", "/troballes", "/sobre", "/docs/"]);
    expect(document.activeElement).toBe(links[0]);
    expect(document.documentElement.style.overflow).toBe("hidden");
    expect(within(panel).getByRole("link", { name: ca.nav.finds }).getAttribute("aria-current")).toBe(
      "page",
    );

    fireEvent.keyDown(document, { key: "Escape" });
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(button.getAttribute("aria-label")).toBe(ca.nav.menuOpen);
    expect(panel.hidden).toBe(true);
    expect(document.activeElement).toBe(button);
    expect(document.documentElement.style.overflow).toBe("");
  });

  it("keeps Tab inside the button and the panel's links while open", () => {
    render(<SiteNav />);
    const button = menuButton();
    fireEvent.click(button);
    const panel = document.getElementById(button.getAttribute("aria-controls") as string) as HTMLElement;
    const links = within(panel).getAllByRole("link");
    links[links.length - 1].focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(document.activeElement).toBe(button);
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(links[links.length - 1]);
  });

  it("closes the menu when a link is chosen and when the route changes", () => {
    const { rerender } = render(<SiteNav />);
    const button = menuButton();
    fireEvent.click(button);
    const panel = document.getElementById(button.getAttribute("aria-controls") as string) as HTMLElement;
    fireEvent.click(within(panel).getByRole("link", { name: ca.nav.about }));
    expect(button.getAttribute("aria-expanded")).toBe("false");

    fireEvent.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    nav.pathname = "/sobre";
    act(() => rerender(<SiteNav />));
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(document.documentElement.style.overflow).toBe("");
  });
});
