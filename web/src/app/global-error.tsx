"use client";
import { Button } from "@/components/ui/button";
import { ca } from "@/strings/ca";
import ErrorLeaf from "@/ui/ErrorLeaf";
import { fontVariables } from "./fonts";
import "./globals.css";

// Replaces the root layout when the layout itself fails, so it brings its own <html>, fonts and
// body. Without the layout there is no theme provider, so this page stays in the light folio.
export default function GlobalError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="ca" className={fontVariables}>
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
