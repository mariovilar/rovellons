"use client";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { ca } from "@/strings/ca";
import ErrorLeaf from "@/ui/ErrorLeaf";

// Any error thrown while a page renders (or in an effect) lands here, inside the root layout,
// instead of Next's English fallback. The error itself is not shown or logged.
export default function PageError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <ErrorLeaf title={ca.errors.pageTitle} message={ca.errors.page} alert>
      <Button type="button" onClick={() => retry()}>
        {ca.errors.retry}
      </Button>
      <Button asChild variant="outline">
        <Link href="/">{ca.errors.backToMap}</Link>
      </Button>
    </ErrorLeaf>
  );
}
