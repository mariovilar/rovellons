import type { Metadata } from "next";
import { ca } from "@/strings/ca";
import "./globals.css";

export const metadata: Metadata = {
  title: ca.site.name,
  description: ca.site.description,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ca">
      <body>{children}</body>
    </html>
  );
}
