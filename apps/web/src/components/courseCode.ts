import type { ThemePaletteName } from "@hiveitu/tokens";

/**
 * Bölüm renkleri; açık ve koyu tonu, üstündeki yazıyla kontrastı hazır olan tema paletleri.
 * Sıra, sık görülen bölümler (BLG, MAT, FIZ, ING, EKO) belirgin ve farklı renk alsın diye seçildi;
 * değişirse derslerin rengi değişir.
 */
export const COURSE_PALETTES = [
  "arduvaz",
  "kehribar",
  "tas",
  "visne",
  "adacayi",
  "gulkurusu",
  "kiremit",
  "kiyi",
  "zeytin",
  "civit",
  "ceviz",
  "murdum",
] as const satisfies readonly ThemePaletteName[];

/** "BLG 223E" → harfler "BLG", numara "223E". Numarasız kodun tamamı harflerdedir. */
export function splitCourseCode(code: string): { letters: string; number: string } {
  const start = code.search(/\d/);
  if (start < 0) return { letters: code.trim(), number: "" };
  return { letters: code.slice(0, start).trim(), number: code.slice(start).trim() };
}

/** Aynı bölümün dersleri aynı renktedir; palet sınırlı olduğu için iki bölüm aynı rengi alabilir. */
export function coursePalette(code: string): ThemePaletteName {
  const index = Array.from(splitCourseCode(code).letters).reduce(
    (hash, char) => (hash * 31 + char.charCodeAt(0)) % COURSE_PALETTES.length,
    0,
  );
  return COURSE_PALETTES[index] ?? COURSE_PALETTES[0];
}
