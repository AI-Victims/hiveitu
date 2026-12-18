import { describe, expect, it } from "vitest";

import { DEFAULT_EMBED_PATH, safeNext } from "./safeNext";

describe("safeNext", () => {
  it("embed altındaki göreli yolu korur", () => {
    expect(safeNext("/embed/courses/42?tab=reviews#top")).toBe("/embed/courses/42?tab=reviews#top");
  });

  it.each([
    null,
    "",
    "/courses",
    "/embed",
    "//evil.example/embed/courses",
    "https://evil.example/embed/courses",
    "/embed/../auth/login",
    "/embed\\..\\auth",
    "/embed/handoff?code=x",
    "javascript:alert(1)",
  ])("güvensiz hedefi (%s) varsayılana çevirir", (next) => {
    expect(safeNext(next)).toBe(DEFAULT_EMBED_PATH);
  });
});
