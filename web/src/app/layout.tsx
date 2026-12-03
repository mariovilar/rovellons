import type { Metadata, Viewport } from "next";
import { ca } from "@/strings/ca";
import SiteNav from "@/ui/SiteNav";
import ThemeProvider from "@/ui/ThemeProvider";
import { fontVariables } from "./fonts";
import { shareMetadata } from "./share";
import { THEME_COLOR } from "./theme";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: ca.site.name,
    template: `%s · ${ca.site.name}`,
  },
  description: ca.site.description,
  // Resolves the relative og:image and og:url of every page to the public origin.
  metadataBase: new URL(ca.site.origin),
  ...shareMetadata("home"),
};

// The browser bar takes the ground colour of each scheme (globals.css --background): by media
// query in the static HTML, then the theme in use once ThemeProvider runs (a chosen scheme can
// differ from the system's).
export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: THEME_COLOR.light },
    { media: "(prefers-color-scheme: dark)", color: THEME_COLOR.dark },
  ],
  viewportFit: "cover",
};

// The document scrolls on content pages under a sticky header; the map page sizes its own
// column to the viewport below the header (100dvh - --header-h). next-themes sets data-theme and
// color-scheme on <html> before hydration, hence suppressHydrationWarning there (one level only).
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ca" className={fontVariables} suppressHydrationWarning>
      <body className="flex min-h-dvh flex-col">
        <ThemeProvider>
          <SiteNav />
          {children}
        </ThemeProvider>
      </body>
    </html>
  );
}
