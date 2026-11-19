import type { Metadata } from "next";
import { ca } from "@/strings/ca";
import SiteNav from "@/ui/SiteNav";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: ca.site.name,
    template: `%s · ${ca.site.name}`,
  },
  description: ca.site.description,
};

// The viewport-high column: the nav sits on top, and the page below scrolls on its own
// (the map page fills it exactly).
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ca">
      <body className="flex h-dvh flex-col">
        <SiteNav />
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">{children}</div>
      </body>
    </html>
  );
}
