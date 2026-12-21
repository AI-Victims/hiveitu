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
  appearancePaletteNames,
  colorPaletteNames,
  colorPalettes,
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

const RGB_COLOR = /^rgba?\(\d{1,3}, \d{1,3}, \d{1,3}(, (?:0|1|0?\.\d+))?\)$/;

function rgbChannels(color: string): [number, number, number] {
  if (color.startsWith("#")) {
    return [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16)) as [number, number, number];
  }
  const values = color.slice(color.indexOf("(") + 1, color.indexOf(")")).split(",");
  return [Number(values[0]), Number(values[1]), Number(values[2])];
}

/** WCAG 2.x göreli parlaklık ve kontrast oranı. */
function luminance(color: string): number {
  const [r, g, b] = rgbChannels(color).map((channel) => {
    const c = channel / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("colorSchemes (#361)", () => {
  it("offers light and dark schemes for each palette", () => {
    expect(colorPaletteNames).toEqual([
      "kehribar",
      "adacayi",
      "arduvaz",
      "kiremit",
      "tas",
      "zeytin",
      "kiyi",
      "civit",
      "murdum",
      "gulkurusu",
      "visne",
      "ceviz",
    ]);
    expect(colorSchemeNames).toEqual([
      "kehribar-light",
      "kehribar-dark",
      "adacayi-light",
      "adacayi-dark",
      "arduvaz-light",
      "arduvaz-dark",
      "kiremit-light",
      "kiremit-dark",
      "tas-light",
      "tas-dark",
      "zeytin-light",
      "zeytin-dark",
      "kiyi-light",
      "kiyi-dark",
      "civit-light",
      "civit-dark",
      "murdum-light",
      "murdum-dark",
      "gulkurusu-light",
      "gulkurusu-dark",
      "visne-light",
      "visne-dark",
      "ceviz-light",
      "ceviz-dark",
    ]);
  });

  it("gives every scheme the same keys", () => {
    const keys = Object.keys(colorSchemes["kehribar-light"]).sort();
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

  it.each(colorSchemeNames)("%s uses valid RGB/RGBA color strings", (name) => {
    for (const value of Object.values(colorSchemes[name])) {
      expect(value).toMatch(RGB_COLOR);
    }
  });

  it.each(colorSchemeNames)("%s avoids pure black and pure white backgrounds", (name) => {
    const s = colorSchemes[name];
    for (const surface of [s.background, s.surface, s.surfaceElevated]) {
      expect(surface).not.toBe("rgb(0, 0, 0)");
      expect(surface).not.toBe("rgb(255, 255, 255)");
    }
  });

  it.each(colorSchemeNames)("%s keeps text readable (WCAG AA)", (name) => {
    const s = colorSchemes[name];
    for (const base of [s.background, s.surface]) {
      expect(contrast(s.textPrimary, base)).toBeGreaterThanOrEqual(7);
      expect(contrast(s.textSecondary, base)).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(s.primaryContrast, s.primary)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(s.secondaryContrast, s.secondary)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(s.primary, s.background)).toBeGreaterThanOrEqual(3);
    expect(contrast(s.errorContrast, s.error)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(s.successSoftText, s.background)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(s.neutralSoftText, s.background)).toBeGreaterThanOrEqual(4.5);
  });

  it("exposes light/dark schemes for each palette", () => {
    for (const name of colorPaletteNames) {
      expect(colorPalettes[name].light).toBe(colorSchemes[`${name}-light`]);
      expect(colorPalettes[name].dark).toBe(colorSchemes[`${name}-dark`]);
    }
  });

  it("limits the appearance picker to the four selected palettes in order", () => {
    expect(appearancePaletteNames).toEqual(["kehribar", "tas", "visne", "civit"]);
  });

  it("uses original Turkish palette names, not raw category labels", () => {
    expect(colorPaletteNames.map((name) => colorPalettes[name].label)).toEqual([
      "Kehribar",
      "Adaçayı",
      "Arduvaz",
      "Kiremit",
      "Taş",
      "Zeytin",
      "Kıyı",
      "Çivit",
      "Mürdüm",
      "Gülkurusu",
      "Vişne",
      "Ceviz",
    ]);
    const banned = [
      "Soft",
      "Modern",
      "Natural",
      "Dark",
      "Warm",
      "Cool",
      "Powerful",
      "Futuristic",
      "Exclusive",
      "Popular",
      "Romantic",
      "Vintage",
      "Traditional",
      "Yumuşak",
      "Doğal",
      "Koyu",
      "Popüler",
    ];
    for (const name of colorPaletteNames) {
      expect(banned).not.toContain(colorPalettes[name].label);
    }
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
        "appearancePaletteNames",
        "colorPaletteNames",
        "colorPalettes",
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
