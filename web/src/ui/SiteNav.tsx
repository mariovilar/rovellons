"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ca } from "@/strings/ca";

type NavItem = {
  href: string;
  label: string;
  // Not a Next route (plan 3 publishes it): rendered as a plain link.
  native?: boolean;
  // Listed in the data but not rendered until its page exists.
  hidden?: boolean;
};

const NAV: readonly NavItem[] = [
  { href: "/", label: ca.nav.map },
  { href: "/troballes", label: ca.nav.finds, hidden: true },
  { href: "/sobre", label: ca.nav.about },
  { href: "/docs/", label: ca.nav.docs, native: true },
];

const linkClass = "rounded underline-offset-4 hover:underline focus-visible:outline-2";

export default function SiteNav() {
  const pathname = usePathname();
  return (
    <nav aria-label={ca.nav.label} className="shrink-0 border-b border-current/20 px-4">
      <ul className="flex flex-wrap gap-x-4 py-2 text-sm">
        {NAV.filter((item) => !item.hidden).map((item) => {
          if (item.native) {
            return (
              <li key={item.href}>
                <a href={item.href} className={linkClass}>
                  {item.label}
                </a>
              </li>
            );
          }
          const current = item.href === pathname;
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={current ? "page" : undefined}
                className={current ? `${linkClass} font-semibold` : linkClass}
              >
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
