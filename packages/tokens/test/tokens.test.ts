/**
 * Tasarım token'larının testleri (#201, #1).
 *
 * Web (MUI teması) ve mobil aynı token'ları kullanır. Bu testler, iki tarafın dayandığı
 * dışa açık adları ve değerlerin biçimini korur; değerlerin kendisini (ör. hangi lacivert)
 * sabitlemez.
 */
import { describe, expect, it } from "vitest";

import * as tokensModule from "../src/index";
import { colors, semanticColors, spacing, tokens, typography } from "../src/index";

const HEX_COLOR = /^#[0-9A-F]{6}$/;

describe("colors", () => {
  it.each(Object.entries(colors))("%s is a six-digit upper-case hex color", (_name, value) => {
    expect(value).toMatch(HEX_COLOR);
  });
});

describe("semanticColors", () => {
  it.each(Object.entries(semanticColors))("%s comes from the color palette", (_name, value) => {
    expect(Object.values(colors)).toContain(value);
  });
});

describe("spacing", () => {
  it.each(Object.entries(spacing))("step %s is a non-negative whole number", (_step, value) => {
    expect(Number.isInteger(value)).toBe(true);
    expect(value).toBeGreaterThanOrEqual(0);
  });

  it("grows with each step", () => {
    const values = Object.values(spacing);
    expect(values).toEqual([...values].sort((a, b) => a - b));
  });
});

describe("typography", () => {
  it.each(Object.entries(typography.fontSize))("font size %s is a positive number", (_name, value) => {
    expect(value).toBeGreaterThan(0);
  });

  it.each(Object.entries(typography.fontWeight))(
    "font weight %s is a CSS weight (100-900)",
    (_name, value) => {
      expect(value % 100).toBe(0);
      expect(value).toBeGreaterThanOrEqual(100);
      expect(value).toBeLessThanOrEqual(900);
    },
  );
});

describe("exports", () => {
  it("exposes the names web and mobile import", () => {
    expect(Object.keys(tokensModule).sort()).toEqual(
      ["colors", "semanticColors", "spacing", "tokens", "typography"].sort(),
    );
  });

  it("groups every token set in `tokens`", () => {
    expect(tokens).toEqual({ colors, semanticColors, spacing, typography });
  });
});
