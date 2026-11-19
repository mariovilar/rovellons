"use client";
import { ca } from "@/strings/ca";
import "./globals.css";

// Replaces the root layout when the layout itself fails, so it brings its own <html>.
export default function GlobalError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="ca">
      <body>
        <title>{`${ca.errors.pageTitle} · ${ca.site.name}`}</title>
        <main className="mx-auto flex w-full max-w-2xl flex-col gap-3 px-4 py-6">
          <h1 className="text-xl font-semibold">{ca.errors.pageTitle}</h1>
          <p role="alert">{ca.errors.page}</p>
          <div className="flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={() => retry()}
              className="h-9 rounded border border-neutral-400 px-3 text-sm font-medium"
            >
              {ca.errors.retry}
            </button>
            {/* A full page load: the root layout itself failed, so its client state is dropped. */}
            {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
            <a href="/" className="underline underline-offset-4">
              {ca.errors.backToMap}
            </a>
          </div>
        </main>
      </body>
    </html>
  );
}
