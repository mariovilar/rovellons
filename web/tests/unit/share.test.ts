import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { shareMetadata, type SharePage } from "@/app/share";
import { ca } from "@/strings/ca";

const pages: SharePage[] = ["home", "sobre", "troballes"];
const root = path.resolve(__dirname, "../../..");

// Width and height from a baseline or progressive JPEG's SOF marker.
function jpegSize(file: string): { width: number; height: number } {
  const b = readFileSync(file);
  let i = 2;
  while (i < b.length) {
    const marker = b[i + 1];
    const len = b.readUInt16BE(i + 2);
    if (marker >= 0xc0 && marker <= 0xc2) return { height: b.readUInt16BE(i + 5), width: b.readUInt16BE(i + 7) };
    i += 2 + len;
  }
  throw new Error(`no SOF in ${file}`);
}

describe("shareMetadata", () => {
  it.each(pages)("gives %s a 1200 × 630 image that exists, with alt text and a large card", (page) => {
    const meta = shareMetadata(page);
    const og = meta.openGraph as { images: { url: string; width: number; height: number; alt: string }[]; locale: string };
    const [image] = og.images;
    expect(image).toMatchObject({ url: `/og/${page}.jpg`, width: 1200, height: 630, alt: ca.og.alt });
    expect(og.locale).toBe("ca_ES");
    expect(jpegSize(path.resolve(__dirname, "../../public", `.${image.url}`))).toEqual({ width: 1200, height: 630 });
    expect(meta.twitter).toMatchObject({ card: "summary_large_image" });
  });

  it("describes /sobre with the first sentence of its 'Què és' text only", () => {
    const og = shareMetadata("sobre").openGraph as { description: string };
    expect(og.description).toBe(
      "Un indicador setmanal, per zones d'uns 5 km², de la proporció esperada de registres de rovellons entre els registres de bolets.",
    );
  });
});

describe("docs share metadata", () => {
  const mkdocs = readFileSync(path.join(root, "mkdocs.yml"), "utf8");
  const main = readFileSync(path.join(root, "docs/overrides/main.html"), "utf8");
  const partial = readFileSync(path.join(root, "docs/overrides/partials/share.html"), "utf8");
  const share = Object.fromEntries(
    [...(/^extra:\n  share:\n((?: {4}\S.*\n)+)/m.exec(mkdocs)?.[1] ?? "").matchAll(/^ {4}(\w+): (.+)$/gm)].map((m) => [m[1], m[2]]),
  );

  it("names the public origin, a 1200 × 630 image that exists, a title and alt text", () => {
    expect(share.origin).toBe(ca.site.origin);
    expect(jpegSize(path.join(root, "docs", share.image))).toEqual({ width: 1200, height: 630 });
    expect(share.title).toBeTruthy();
    expect(share.alt).toBeTruthy();
  });

  it("is included in every docs page's head, with absolute URLs and a large card", () => {
    expect(main).toMatch(/{% block extrahead %}[\s\S]*{% include "partials\/share.html" %}[\s\S]*{% endblock %}/);
    for (const tag of ["og:title", "og:description", "og:url", "og:image", "og:image:alt", "og:image:width", "twitter:card"]) {
      expect(partial).toContain(`"${tag}"`);
    }
    expect(partial).toContain('set base = share.origin ~ "/docs/"');
    expect(partial).toContain('content="summary_large_image"');
  });
});
