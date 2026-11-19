import path from "node:path";
import { describe, expect, it } from "vitest";
// @ts-expect-error plain .mjs module shared with scripts/copy-bundle.mjs
import { validateBundle } from "../../scripts/validate-bundle.mjs";

const FIXTURE = path.resolve(__dirname, "../../fixtures/bundle");

describe("fixture bundle", () => {
  it("test_fixture_matches_schema", () => {
    expect(validateBundle(FIXTURE)).toEqual([]);
  });
});
