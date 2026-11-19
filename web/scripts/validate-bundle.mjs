// Schema validation of a bundle directory, shared by copy-bundle and the unit test.
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath } from "node:url";
import Ajv from "ajv";
import addFormats from "ajv-formats";

const here = path.dirname(fileURLToPath(import.meta.url));
export const SCHEMA_DIR = path.resolve(here, "../../contracts/bundle");

const SEASON_RE = /^(\d{4})\.json\.gz$/;
const DETAIL_RE = /^(\d{4})\.detail\.json\.gz$/;

function loadSchema(name) {
  return JSON.parse(fs.readFileSync(path.join(SCHEMA_DIR, `${name}.schema.json`), "utf8"));
}

export function makeValidators() {
  const ajv = new Ajv({ allErrors: true, strict: false });
  addFormats(ajv);
  return {
    manifest: ajv.compile(loadSchema("manifest")),
    cells: ajv.compile(loadSchema("cells")),
    season: ajv.compile(loadSchema("season")),
    detail: ajv.compile(loadSchema("season_detail")),
  };
}

function readJson(file) {
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

function readGzJson(file) {
  return JSON.parse(zlib.gunzipSync(fs.readFileSync(file)).toString("utf8"));
}

/** Validate a bundle directory. Returns a list of error strings (empty when valid). */
export function validateBundle(dir) {
  const v = makeValidators();
  const errors = [];

  const check = (validate, data, label) => {
    if (!validate(data)) {
      for (const e of validate.errors ?? []) {
        errors.push(`${label}: ${e.instancePath || "/"} ${e.message}`);
      }
    }
  };

  let manifest = null;
  try {
    manifest = readJson(path.join(dir, "manifest.json"));
    check(v.manifest, manifest, "manifest.json");
  } catch (e) {
    errors.push(`manifest.json: ${e.message}`);
  }
  try {
    check(v.cells, readJson(path.join(dir, "cells.json")), "cells.json");
  } catch (e) {
    errors.push(`cells.json: ${e.message}`);
  }

  const seasonsDir = path.join(dir, "seasons");
  const seen = { season: new Set(), detail: new Set() };
  const names = fs.existsSync(seasonsDir) ? fs.readdirSync(seasonsDir).sort() : [];
  for (const name of names) {
    const file = path.join(seasonsDir, name);
    const label = `seasons/${name}`;
    let m;
    try {
      if ((m = SEASON_RE.exec(name))) {
        seen.season.add(Number(m[1]));
        check(v.season, readGzJson(file), label);
      } else if ((m = DETAIL_RE.exec(name))) {
        seen.detail.add(Number(m[1]));
        check(v.detail, readGzJson(file), label);
      } else {
        errors.push(`${label}: unexpected file (matches neither season nor detail pattern)`);
      }
    } catch (e) {
      errors.push(`${label}: ${e.message}`);
    }
  }

  for (const s of manifest?.seasons ?? []) {
    if (!seen.season.has(s)) errors.push(`seasons/${s}.json.gz: missing (listed in manifest.seasons)`);
    if (!seen.detail.has(s)) errors.push(`seasons/${s}.detail.json.gz: missing (listed in manifest.seasons)`);
  }
  return errors;
}
