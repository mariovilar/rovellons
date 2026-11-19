import type { Metadata } from "next";
import Link from "next/link";
import { ca } from "@/strings/ca";

export const metadata: Metadata = {
  title: ca.errors.notFoundTitle,
};

// Exported as out/404.html, inside the root layout (with the navigation).
export default function NotFound() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-3 px-4 py-6">
      <h1 className="text-xl font-semibold">{ca.errors.notFoundTitle}</h1>
      <p>{ca.errors.notFound}</p>
      <p>
        <Link href="/" className="underline underline-offset-4">
          {ca.errors.backToMap}
        </Link>
      </p>
    </main>
  );
}
