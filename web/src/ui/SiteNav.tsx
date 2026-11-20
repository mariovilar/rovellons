"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { ca } from "@/strings/ca";
import BrandMark from "./BrandMark";
import Icon from "./Icon";

type NavItem = {
  href: string;
  label: string;
  // Not a Next route (the MkDocs site, in English): a plain link with hreflang="en".
  docs?: boolean;
};

const NAV: readonly NavItem[] = [
  { href: "/", label: ca.nav.map },
  { href: "/troballes", label: ca.nav.finds },
  { href: "/sobre", label: ca.nav.about },
  { href: "/docs/", label: ca.nav.docs, docs: true },
];

// The inline row needs 573 px (measured in Chromium with the fonts loaded: brand 132, links 393,
// gap 16, gutters 32), so the links show from 640 px (40rem, --breakpoint-nav in globals.css)
// and a menu button replaces them below. Keep both values in step.
const NAV_QUERY = "(min-width: 40rem)";

function NavLabel({ item }: { item: NavItem }) {
  return (
    <>
      {item.label}
      {item.docs && (
        <>
          {" "}
          <span className="ml-1 text-[0.8125rem] text-ink-muted">{ca.nav.docsLang}</span>
        </>
      )}
    </>
  );
}

function NavAnchor({
  item,
  current,
  className,
  onClick,
  children,
}: {
  item: NavItem;
  current: boolean;
  className: string;
  onClick?: () => void;
  children: React.ReactNode;
}) {
  if (item.docs) {
    return (
      <a href={item.href} hrefLang="en" className={className} onClick={onClick}>
        {children}
      </a>
    );
  }
  return (
    <Link href={item.href} aria-current={current ? "page" : undefined} className={className} onClick={onClick}>
      {children}
    </Link>
  );
}

// Inline link: the active page carries a verdigris bar on the header's hairline, like the index
// tab of a plate; hover draws the same bar.
const inlineLink =
  "relative flex h-full items-center px-3 text-[0.9375rem] text-ink no-underline " +
  "after:absolute after:inset-x-3 after:bottom-[-1px] after:h-[3px] after:origin-left after:scale-x-0 after:bg-verdet " +
  "after:transition-transform after:duration-200 after:ease-out motion-reduce:after:transition-none " +
  "hover:after:scale-x-100 aria-[current=page]:after:scale-x-100";

// Menu link: a full-width row in the heading face; the current page is underlined by the bar.
const panelLink =
  "group flex min-h-16 items-center border-b border-rule font-display text-2xl text-ink no-underline";
const panelMark =
  "relative after:absolute after:inset-x-0 after:-bottom-1 after:h-[3px] after:bg-verdet after:scale-x-0 " +
  "group-aria-[current=page]:after:scale-x-100";

export default function SiteNav() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const headerRef = useRef<HTMLElement>(null);

  // A route change closes the menu (state adjusted during render, not in an effect).
  const [shownFor, setShownFor] = useState(pathname);
  if (shownFor !== pathname) {
    setShownFor(pathname);
    setOpen(false);
  }

  const close = useCallback(() => {
    setOpen(false);
    buttonRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!open) return;
    const root = document.documentElement;
    root.style.overflow = "hidden";
    // The page behind the menu is inert: no scroll, no focus, no clicks.
    const header = headerRef.current;
    const behind = Array.from(document.body.children).filter((el) => !header || !el.contains(header));
    behind.forEach((el) => el.setAttribute("inert", ""));
    panelRef.current?.querySelector<HTMLElement>("a")?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close();
        return;
      }
      if (e.key !== "Tab") return;
      const button = buttonRef.current;
      const links = Array.from(panelRef.current?.querySelectorAll<HTMLElement>("a") ?? []);
      if (!button || links.length === 0) return;
      const ring = [button, ...links];
      const i = ring.indexOf(document.activeElement as HTMLElement);
      const next = e.shiftKey ? (i <= 0 ? ring.length - 1 : i - 1) : i < 0 || i === ring.length - 1 ? 0 : i + 1;
      e.preventDefault();
      ring[next].focus();
    };
    // Widening past the breakpoint swaps the menu for the inline links.
    const wide = window.matchMedia?.(NAV_QUERY);
    const onWide = (e: MediaQueryListEvent) => {
      if (e.matches) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    wide?.addEventListener("change", onWide);
    return () => {
      root.style.overflow = "";
      behind.forEach((el) => el.removeAttribute("inert"));
      document.removeEventListener("keydown", onKey);
      wide?.removeEventListener("change", onWide);
    };
  }, [open, close]);

  return (
    <>
      <header
        ref={headerRef}
        className="sticky top-0 z-50 h-[var(--header-h)] shrink-0 border-b border-rule bg-ground"
      >
        <div className="mx-auto flex h-full max-w-[90rem] items-center gap-4 pr-[max(0.25rem,env(safe-area-inset-right))] pl-[max(1rem,env(safe-area-inset-left))] nav:pr-[max(1rem,env(safe-area-inset-right))]">
          <Link
            href="/"
            aria-label={ca.nav.home}
            className="-ml-1 flex min-h-11 items-center gap-2.5 rounded-plate px-1 text-ink no-underline"
          >
            <BrandMark size={28} />
            <span className="font-display text-[1.375rem] leading-none font-semibold tracking-[-0.01em]">
              {ca.site.name}
            </span>
          </Link>

          <nav aria-label={ca.nav.label} className="ml-auto hidden h-full nav:block">
            <ul className="flex h-full items-stretch">
              {NAV.map((item) => (
                <li key={item.href}>
                  <NavAnchor item={item} current={item.href === pathname} className={inlineLink}>
                    <NavLabel item={item} />
                  </NavAnchor>
                </li>
              ))}
            </ul>
          </nav>

          <button
            ref={buttonRef}
            type="button"
            data-menu-button=""
            aria-expanded={open}
            aria-controls={panelId}
            aria-label={open ? ca.nav.menuClose : ca.nav.menuOpen}
            onClick={() => (open ? close() : setOpen(true))}
            className="ml-auto flex size-12 items-center justify-center rounded-plate text-ink hover:text-verdet nav:hidden"
          >
            <Icon name={open ? "close" : "menu"} size={24} />
          </button>
        </div>

        <div
          ref={panelRef}
          id={panelId}
          hidden={!open}
          className="fixed inset-x-0 top-[var(--header-h)] bottom-0 overflow-y-auto overscroll-contain bg-ground nav:hidden"
        >
          <div className="flex min-h-full flex-col px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))]">
            <nav aria-label={ca.nav.label}>
              <ul>
                {NAV.map((item) => (
                  <li key={item.href}>
                    <NavAnchor
                      item={item}
                      current={item.href === pathname}
                      className={panelLink}
                      onClick={() => setOpen(false)}
                    >
                      <span className={panelMark}>{item.label}</span>
                      {item.docs && (
                        <>
                          {" "}
                          <span className="ml-2 font-ui text-sm text-ink-muted">{ca.nav.docsLang}</span>
                        </>
                      )}
                    </NavAnchor>
                  </li>
                ))}
              </ul>
            </nav>
            <div className="mt-auto flex items-center gap-3 pt-10 text-sm text-ink-muted">
              <BrandMark size={40} />
              <p className="max-w-[28ch]">{ca.site.description}</p>
            </div>
          </div>
        </div>
      </header>
      {/* Without JavaScript the menu button cannot work: hide it and show the links as a row. */}
      <noscript>
        <style>{"[data-menu-button]{display:none!important}"}</style>
        <nav
          aria-label={ca.nav.label}
          className="flex h-11 items-stretch gap-1 overflow-x-auto border-b border-rule bg-ground px-2 text-sm nav:hidden"
        >
          {NAV.map((item) => (
            <a
              key={item.href}
              href={item.href}
              hrefLang={item.docs ? "en" : undefined}
              className="flex items-center px-2 whitespace-nowrap text-ink"
            >
              <NavLabel item={item} />
            </a>
          ))}
        </nav>
      </noscript>
    </>
  );
}
