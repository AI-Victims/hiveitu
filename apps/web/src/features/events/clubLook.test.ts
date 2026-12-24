import { colorSchemes } from "@hiveitu/tokens";
import { expect, test } from "vitest";

import { CLUB_PALETTES, clubInitials, clubPalette } from "./clubLook";

/** Mobil ve web'de aynı tablo; biri değişirse diğerinin testi de değişmeli. */
const EXPECTED_PALETTES = [
  [1, "civit"],
  [2, "visne"],
  [3, "adacayi"],
  [4, "murdum"],
  [5, "kehribar"],
  [6, "kiyi"],
  [7, "gulkurusu"],
  [8, "zeytin"],
  [9, "arduvaz"],
  [10, "kiremit"],
  [11, "tas"],
  [12, "ceviz"],
  [13, "civit"],
] as const;

const EXPECTED_INITIALS = [
  ["Müzik Kulübü", "MK"],
  ["İşletme Kulübü", "İK"],
  ["ışık ve ses kulübü", "IK"],
  ["Dağcılık", "D"],
  ["İTÜ Robotik Kulübü", "RK"],
  ["itü Satranç Kulübü", "SK"],
  ["İTÜ ACM", "A"],
  ["İTÜ", "İ"],
  ["  “Genç”   (Yeşilay) ", "GY"],
  ["", "?"],
] as const;

test.each(EXPECTED_PALETTES)("%i numaralı kulübün paleti %s", (id, palette) => {
  expect(clubPalette(id)).toBe(palette);
});

test.each(EXPECTED_INITIALS)("%s adının baş harfleri %s", (name, initials) => {
  expect(clubInitials(name)).toBe(initials);
});

function luminance(rgb: string): number {
  const [r, g, b] = rgb.match(/\d+/g)!.map((part) => {
    const value = Number(part) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

test.each(CLUB_PALETTES.flatMap((name) => [`${name}-light`, `${name}-dark`] as const))(
  "%s kutusunda baş harfler okunur (en az 4,5:1)",
  (scheme) => {
    const { primary, primaryContrast } = colorSchemes[scheme];
    const [low, high] = [luminance(primary), luminance(primaryContrast)].sort((a, b) => a - b);
    expect((high + 0.05) / (low + 0.05)).toBeGreaterThanOrEqual(4.5);
  },
);
