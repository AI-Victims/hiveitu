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
  ["ITU Dağcılık Kulübü", "DK"],
  ["İTÜ ACM", "A"],
  ["🎵 Müzik Kulübü 🎵", "MK"],
  ["3D Baskı Kulübü", "3K"],
  ["Satranç & Go", "SG"],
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
  const weights = [0.2126, 0.7152, 0.0722];
  return weights.reduce((sum, weight, index) => {
    const value = Number(rgb.match(/\d+/g)?.[index]) / 255;
    return sum + weight * (value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
  }, 0);
}

test.each(CLUB_PALETTES.flatMap((name) => [`${name}-light`, `${name}-dark`] as const))(
  "%s kutusunda baş harfler okunur (en az 4,5:1)",
  (scheme) => {
    const { primary, primaryContrast } = colorSchemes[scheme];
    const box = luminance(primary) + 0.05;
    const text = luminance(primaryContrast) + 0.05;
    expect(Math.max(box / text, text / box)).toBeGreaterThanOrEqual(4.5);
  },
);
