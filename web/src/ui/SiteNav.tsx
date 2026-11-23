"use client";
import { MenuIcon, XIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import { ca } from "@/strings/ca";
import BrandMark from "./BrandMark";
import ThemeToggle from "./ThemeToggle";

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

// Where the inline links replace the menu button. The inline row with the theme toggle measures
// 643 px in Chromium with the fonts loaded (brand 151 - 4, links 394, toggle 44 - 6, gaps 2 x 16,
// gutters 32; task-6 report), so the links show from 720 px (45rem), leaving 77 px for font
// fallback and text zoom. Below it the row holds the brand, the toggle and the menu button
// (255 px at 320). Must equal --breakpoint-nav in globals.css (tests/unit/tokens.test.ts).
export const NAV_QUERY = "(min-width: 45rem)";

function DocsLang({ className }: { className: string }) {
  return (
    <>
      {" "}
      <span className={className}>{ca.nav.docsLang}</span>
    </>
  );
}

// Extra props (onClick, ref) come from SheetClose asChild and are passed through.
function NavAnchor({
  item,
  current,
  className,
  children,
  ...rest
}: {
  item: NavItem;
  current: boolean;
  className: string;
  children: React.ReactNode;
} & Omit<React.ComponentProps<"a">, "href" | "className" | "children">) {
  if (item.docs) {
    return (
      <a {...rest} href={item.href} hrefLang="en" className={className}>
        {children}
      </a>
    );
  }
  return (
    <Link {...rest} href={item.href} aria-current={current ? "page" : undefined} className={className}>
      {children}
    </Link>
  );
}

function Brand() {
  return (
    <Link
      href="/"
      aria-label={ca.nav.home}
      className="-ml-1 flex min-h-11 items-center gap-2.5 rounded-md px-1 text-foreground no-underline"
    >
      <BrandMark size={32} />
      <span className="font-display text-[1.625rem] leading-none font-medium tracking-[-0.005em]">
        {ca.site.name}
      </span>
    </Link>
  );
}

// Inline link, in the folio's serif: the current page carries a leaf-green bar on the header's
// engraved rule; hover draws the same bar.
const inlineLink =
  "relative flex h-full items-center px-3 font-display text-[1.0625rem] text-foreground no-underline " +
  "after:absolute after:inset-x-3 after:bottom-[-1px] after:h-[2px] after:origin-left after:scale-x-0 after:bg-primary " +
  "after:transition-transform after:duration-200 after:ease-out motion-reduce:after:transition-none " +
  "hover:after:scale-x-100 aria-[current=page]:after:scale-x-100";

// Menu link: a full-width row in the display serif, rows divided by sepia hairlines; the current
// page is underlined by the leaf bar.
const panelLink =
  "group flex min-h-16 items-baseline border-b border-border pt-5 pb-3 font-display text-3xl text-foreground no-underline";
const panelMark =
  "relative after:absolute after:inset-x-0 after:-bottom-1 after:h-[2px] after:bg-primary after:scale-x-0 " +
  "group-aria-[current=page]:after:scale-x-100";

// The engraved rule under the header row: a strong sepia line and a hairline 3 px under it.
const engravedRule =
  "border-b border-rule-strong after:pointer-events-none after:absolute after:inset-x-0 after:top-full " +
  "after:h-[4px] after:border-b after:border-border after:bg-background";

const rowClass =
  "mx-auto flex h-full max-w-[90rem] items-center gap-4 pr-[max(0.25rem,env(safe-area-inset-right))] pl-[max(1rem,env(safe-area-inset-left))]";

export default function SiteNav() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const linksRef = useRef<HTMLUListElement>(null);

  // A route change closes the menu (state adjusted during render, not in an effect).
  const [shownFor, setShownFor] = useState(pathname);
  if (shownFor !== pathname) {
    setShownFor(pathname);
    setOpen(false);
  }

  // Widening past the breakpoint swaps the menu for the inline links.
  useEffect(() => {
    if (!open) return;
    const wide = window.matchMedia?.(NAV_QUERY);
    const onWide = (e: MediaQueryListEvent) => {
      if (e.matches) setOpen(false);
    };
    wide?.addEventListener("change", onWide);
    return () => wide?.removeEventListener("change", onWide);
  }, [open]);

  return (
    <>
      <header className={cn("sticky top-0 z-40 h-[var(--header-h)] shrink-0 bg-background", engravedRule)}>
        <div className={cn(rowClass, "nav:pr-[max(1rem,env(safe-area-inset-right))]")}>
          <Brand />

          <nav aria-label={ca.nav.label} className="ml-auto hidden h-full nav:block">
            <ul className="flex h-full items-stretch">
              {NAV.map((item) => (
                <li key={item.href}>
                  <NavAnchor item={item} current={item.href === pathname} className={inlineLink}>
                    {item.label}
                    {item.docs && <DocsLang className="ml-1 font-ui text-[0.8125rem] text-muted-foreground" />}
                  </NavAnchor>
                </li>
              ))}
            </ul>
          </nav>

          {/* The light/dark toggle sits in the row at every width: after the links on wide
              screens, before the menu button on narrow ones (both fit at 320 px: see NAV_QUERY).
              Wide: 24 px from the last link's text to the icon (its 12 px padding and the button's
              12 px inset), as in the docs header. */}
          <div className="ml-auto flex items-center nav:-ml-4 nav:-mr-1.5">
            <ThemeToggle />

            {/* Below the breakpoint: a shadcn Sheet (Radix Dialog) brings the focus trap, Escape,
                scroll lock, the inert page behind and focus return to this button. */}
            <Sheet open={open} onOpenChange={setOpen}>
              <SheetTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  data-menu-button=""
                  aria-label={ca.nav.menuOpen}
                  className="nav:hidden"
                >
                  <MenuIcon />
                </Button>
              </SheetTrigger>
              <SheetContent
                side="top"
                showCloseButton={false}
                className="inset-0 h-dvh gap-0 border-0 p-0 shadow-none"
                onOpenAutoFocus={(e) => {
                  e.preventDefault();
                  linksRef.current?.querySelector<HTMLElement>("a")?.focus();
                }}
              >
                <SheetTitle className="sr-only">{ca.nav.label}</SheetTitle>
                <SheetDescription className="sr-only">{ca.site.description}</SheetDescription>
                {/* The sheet repeats the header row, so the toggle stays where it was and the
                    close button sits where the menu button was. */}
                <div className={cn("relative h-[var(--header-h)] shrink-0", engravedRule)}>
                  <div className={rowClass}>
                    <Brand />
                    <div className="ml-auto flex items-center">
                      <ThemeToggle />
                      <SheetClose asChild>
                        <Button variant="ghost" size="icon" aria-label={ca.nav.menuClose}>
                          <XIcon />
                        </Button>
                      </SheetClose>
                    </div>
                  </div>
                </div>
                <div className="flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain px-5 pt-1 pb-[max(1.5rem,env(safe-area-inset-bottom))]">
                  <nav aria-label={ca.nav.label}>
                    <ul ref={linksRef}>
                      {NAV.map((item) => (
                        <li key={item.href}>
                          {/* Choosing a link closes the sheet; Radix returns focus to the menu
                              button, also for the current page where no navigation follows. */}
                          <SheetClose asChild>
                            <NavAnchor item={item} current={item.href === pathname} className={panelLink}>
                              <span className={panelMark}>{item.label}</span>
                              {item.docs && <DocsLang className="ml-2 font-ui text-sm text-muted-foreground" />}
                            </NavAnchor>
                          </SheetClose>
                        </li>
                      ))}
                    </ul>
                  </nav>
                  <div className="mt-auto flex items-center gap-4 border-t border-border pt-6 text-muted-foreground">
                    <BrandMark size={48} />
                    <p className="max-w-[30ch] font-display text-lg leading-snug">{ca.site.description}</p>
                  </div>
                </div>
              </SheetContent>
            </Sheet>
          </div>
        </div>
      </header>
      {/* Without JavaScript the menu button and the theme toggle cannot work: hide them and show
          the links as a row that wraps onto as many lines as it needs. */}
      <noscript>
        <style>{"[data-menu-button],[data-theme-toggle]{display:none!important}"}</style>
        <nav
          aria-label={ca.nav.label}
          className="mt-[4px] flex flex-wrap gap-x-1 border-b border-border bg-background px-2 py-1 font-display nav:hidden"
        >
          {NAV.map((item) => (
            <a
              key={item.href}
              href={item.href}
              hrefLang={item.docs ? "en" : undefined}
              aria-current={!item.docs && item.href === pathname ? "page" : undefined}
              className="flex min-h-11 items-center px-2 text-foreground aria-[current=page]:underline aria-[current=page]:decoration-primary aria-[current=page]:decoration-2"
            >
              {item.label}
              {item.docs && <DocsLang className="ml-1 font-ui text-[0.8125rem] text-muted-foreground" />}
            </a>
          ))}
        </nav>
      </noscript>
    </>
  );
}
