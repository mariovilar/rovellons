import type { Metadata, Viewport } from "next";
import { ca } from "@/strings/ca";
import SiteNav from "@/ui/SiteNav";
import { fontVariables } from "./fonts";
import { THEME_COLOR } from "./theme";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: ca.site.name,
    template: `%s · ${ca.site.name}`,
  },
  description: ca.site.description,
};

// The browser bar takes the ground colour of each scheme (globals.css --background).
export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: THEME_COLOR.light },
    { media: "(prefers-color-scheme: dark)", color: THEME_COLOR.dark },
  ],
  viewportFit: "cover",
};

// The document scrolls on content pages under a sticky header; the map page sizes its own
// column to the viewport below the header (100dvh - --header-h).
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ca" className={fontVariables}>
      <body className="flex min-h-dvh flex-col">
        <SiteNav />
        {children}
      </body>
    </html>
  );
}
