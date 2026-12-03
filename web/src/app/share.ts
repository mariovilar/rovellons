import type { Metadata } from "next";
import { ca } from "@/strings/ca";

// Share metadata (Open Graph, Twitter/X card) per page. The images are public/og/<page>.jpg,
// drawn by scripts/og-images.mjs from the same copy: keep its PAGES in step with this list.

const OG_SIZE = { width: 1200, height: 630 } as const;

// The first sentence of a paragraph (the /sobre "Què és" text runs on past it).
const firstSentence = (text: string) => text.slice(0, text.indexOf(". ") + 1) || text;

const PAGES = {
  home: { path: "/", title: ca.site.name, description: ca.site.description },
  sobre: {
    path: "/sobre",
    title: `${ca.about.heading} · ${ca.site.name}`,
    description: firstSentence(ca.about.what),
  },
  troballes: {
    path: "/troballes",
    title: `${ca.findings.heading} · ${ca.site.name}`,
    description: ca.findings.intro,
  },
} as const;

export type SharePage = keyof typeof PAGES;

/** openGraph and twitter for one page. A page's openGraph replaces the layout's whole, so each
 * page that has its own image sets all of it. */
export function shareMetadata(page: SharePage): Pick<Metadata, "openGraph" | "twitter"> {
  const { path, title, description } = PAGES[page];
  const image = { url: `/og/${page}.jpg`, ...OG_SIZE, type: "image/jpeg", alt: ca.og.alt };
  return {
    openGraph: {
      type: "website",
      locale: "ca_ES",
      siteName: ca.site.name,
      url: path,
      title,
      description,
      images: [image],
    },
    twitter: { card: "summary_large_image", title, description, images: [image] },
  };
}
