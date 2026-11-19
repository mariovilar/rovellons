"use client";
import Link from "next/link";
import { ca } from "@/strings/ca";

// Any error thrown while a page renders (or in an effect) lands here, inside the root layout,
// instead of Next's English fallback. The error itself is not shown or logged.
export default function PageError({ retry }: { error: unknown; retry: () => void }) {
  return (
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
        <Link href="/" className="underline underline-offset-4">
          {ca.errors.backToMap}
        </Link>
      </div>
    </main>
  );
}
