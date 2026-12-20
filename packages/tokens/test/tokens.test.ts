/**
 * Tasarım token'larının testleri (#201, #1).
 *
 * Web (MUI teması) ve mobil aynı token'ları kullanır. Bu testler, iki tarafın dayandığı
 * dışa açık adları ve değerlerin biçimini korur; değerlerin kendisini (ör. hangi lacivert)
 * sabitlemez.
 */
import { describe, expect, it } from "vitest";

import * as tokensModule from "../src/index";
import {
  colorSchemeNames,
  colorSchemes,
  colors,
  scrimOpacity,
  semanticColors,
  spacing,
  tokens,
  typography,
} from "../src/index";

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

/** WCAG 2.x göreli parlaklık ve kontrast oranı. */
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("colorSchemes (#361)", () => {
  it("offers light, black dark and navy dim schemes", () => {
    expect(colorSchemeNames).toEqual(["light", "dark", "dim"]);
  });

  it("gives every scheme the same keys", () => {
    const keys = Object.keys(colorSchemes.light).sort();
    for (const name of colorSchemeNames) {
      expect(Object.keys(colorSchemes[name]).sort()).toEqual(keys);
    }
  });

  it("covers every semantic color name", () => {
    for (const name of colorSchemeNames) {
      expect(Object.keys(colorSchemes[name])).toEqual(
        expect.arrayContaining(Object.keys(semanticColors)),
      );
    }
  });

  it.each(colorSchemeNames)("%s takes its values from the color palette", (name) => {
    for (const value of Object.values(colorSchemes[name])) {
      expect(Object.values(colors)).toContain(value);
    }
  });

  it.each(colorSchemeNames)("%s keeps text readable (WCAG AAA / AA)", (name) => {
    const s = colorSchemes[name];
    for (const base of [s.background, s.surface]) {
      expect(contrast(s.textPrimary, base)).toBeGreaterThanOrEqual(7);
      expect(contrast(s.textSecondary, base)).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(s.primaryContrast, s.primary)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(s.secondaryContrast, s.secondary)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(s.primary, s.background)).toBeGreaterThanOrEqual(3);
  });

  it("uses ITU yellow as the accent on dark schemes and ITU navy on light", () => {
    expect(colorSchemes.light.primary).toBe(colors.ituNavy);
    expect(colorSchemes.dark.primary).toBe(colors.ituYellow);
    expect(colorSchemes.dim.primary).toBe(colors.ituYellow);
  });

  it("has a scrim opacity between 0 and 1", () => {
    expect(scrimOpacity).toBeGreaterThan(0);
    expect(scrimOpacity).toBeLessThan(1);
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
      [
        "colorSchemeNames",
        "colorSchemes",
        "colors",
        "scrimOpacity",
        "semanticColors",
        "spacing",
        "tokens",
        "typography",
      ].sort(),
    );
  });

  it("groups every token set in `tokens`", () => {
    expect(tokens).toEqual({ colors, semanticColors, colorSchemes, spacing, typography });
  });
});
