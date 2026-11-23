"use client";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { ca } from "@/strings/ca";
import ErrorLeaf from "@/ui/ErrorLeaf";
import { applyStoredTheme } from "@/ui/storedTheme";
import { fontVariables } from "./fonts";
import "./globals.css";

// Replaces the root layout when the layout itself fails, so it brings its own <html>, fonts and
// body. There is no theme provider here: before the effect runs, globals.css follows the system's
// scheme (no data-theme); the effect then applies the reader's stored choice, else the system's.
export default function GlobalError({ retry }: { error: unknown; retry: () => void }) {
  useEffect(() => applyStoredTheme(), []);
  return (
    <html lang="ca" className={fontVariables} suppressHydrationWarning>
      <body className="flex min-h-dvh flex-col">
        <title>{`${ca.errors.pageTitle} · ${ca.site.name}`}</title>
        <ErrorLeaf title={ca.errors.pageTitle} message={ca.errors.page} alert>
          <Button type="button" onClick={() => retry()}>
            {ca.errors.retry}
          </Button>
          {/* A full page load: the root layout itself failed, so its client state is dropped. */}
          <Button asChild variant="outline">
            {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
            <a href="/">{ca.errors.backToMap}</a>
          </Button>
        </ErrorLeaf>
      </body>
    </html>
  );
}
