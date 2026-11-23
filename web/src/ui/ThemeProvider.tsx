"use client";
import { ThemeProvider as NextThemesProvider, useTheme } from "next-themes";
import { usePathname } from "next/navigation";
import { useEffect } from "react";
import { THEME_COLOR, THEME_STORAGE_KEY } from "@/app/theme";

// The browser bar follows the theme in use, also when the reader's choice differs from the
// system: both theme-color metas (one per media query, layout.tsx) take its background. Re-run
// on route changes in case the metadata is rendered again.
function ThemeColor() {
  const { resolvedTheme } = useTheme();
  const pathname = usePathname();
  useEffect(() => {
    if (resolvedTheme !== "light" && resolvedTheme !== "dark") return;
    for (const meta of document.querySelectorAll('meta[name="theme-color"]')) {
      meta.setAttribute("content", THEME_COLOR[resolvedTheme]);
    }
  }, [resolvedTheme, pathname]);
  return null;
}

/**
 * Light/dark as shadcn sets it up for Next.js (next-themes). Its blocking inline script, first in
 * <body>, sets data-theme on <html> before anything is painted: the stored choice, else the
 * system's scheme (followed live). The toggle stores "light" or "dark" and never goes back to
 * "system", like the docs' Material toggle. Without JavaScript nothing is set and globals.css
 * falls back to the system's scheme (its :root:not([data-theme]) block).
 */
export default function ThemeProvider({ children }: { children: React.ReactNode }) {
  return (
    <NextThemesProvider
      attribute="data-theme"
      storageKey={THEME_STORAGE_KEY}
      defaultTheme="system"
      enableSystem
      disableTransitionOnChange
    >
      <ThemeColor />
      {children}
    </NextThemesProvider>
  );
}
