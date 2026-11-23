import type { Metadata } from "next";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { ca } from "@/strings/ca";
import ErrorLeaf from "@/ui/ErrorLeaf";

export const metadata: Metadata = {
  title: ca.errors.notFoundTitle,
};

// Exported as out/404.html, inside the root layout (with the navigation).
export default function NotFound() {
  return (
    <ErrorLeaf title={ca.errors.notFoundTitle} message={ca.errors.notFound}>
      <Button asChild>
        <Link href="/">{ca.errors.backToMap}</Link>
      </Button>
    </ErrorLeaf>
  );
}
