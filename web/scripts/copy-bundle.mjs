// Validate $BUNDLE_DIR (default web/fixtures/bundle) and copy it into web/public/data/.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateBundle } from "./validate-bundle.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const webDir = path.resolve(here, "..");
const src = path.resolve(process.env.BUNDLE_DIR ?? path.join(webDir, "fixtures/bundle"));
const dest = path.join(webDir, "public/data");

const errors = validateBundle(src);
if (errors.length > 0) {
  console.error(`copy-bundle: ${src} does not match the contract:`);
  for (const e of errors) console.error(`  ${e}`);
  process.exit(1);
}

fs.rmSync(dest, { recursive: true, force: true });
fs.mkdirSync(path.dirname(dest), { recursive: true });
fs.cpSync(src, dest, { recursive: true });
console.log(`copy-bundle: ${src} -> ${dest}`);
