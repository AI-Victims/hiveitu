/** Kulübün listedeki rengi ve baş harfleri; mobildeki `features/events/clubLook.ts` ile aynı eşleme (#465). */
import type { ThemePaletteName } from "@hiveitu/tokens";

/**
 * Renkler tema paletlerinden gelir: açık ve koyu tonu, üstündeki yazıyla kontrastı hazırdır.
 * Yakın tonlar art arda gelmez. Sıra değişirse kulüplerin rengi değişir.
 */
export const CLUB_PALETTES = [
  "ceviz",
  "civit",
  "visne",
  "adacayi",
  "murdum",
  "kehribar",
  "kiyi",
  "gulkurusu",
  "zeytin",
  "arduvaz",
  "kiremit",
  "tas",
] as const satisfies readonly ThemePaletteName[];

/** Aynı kulüp her yerde aynı renktedir; palet sınırlı olduğu için iki kulüp aynı rengi alabilir. */
export function clubPalette(clubId: number): ThemePaletteName {
  return CLUB_PALETTES[clubId % CLUB_PALETTES.length] ?? CLUB_PALETTES[0];
}

/**
 * İlk ve son kelimenin baş harfleri: "Müzik Kulübü" → "MK". Baştaki "İTÜ" atlanır; yoksa
 * "İTÜ … Kulübü" adlarının hepsi "İK" olurdu.
 */
export function clubInitials(name: string): string {
  const words = name
    .split(/\s+/)
    .map((word) => word.replace(/^["'“”‘’([&–-]+/, "").toLocaleUpperCase("tr-TR"))
    .filter(Boolean);
  if (words.length > 1 && words[0] === "İTÜ") words.shift();
  const first = words[0]?.charAt(0) ?? "?";
  const last = words.length > 1 ? words[words.length - 1]?.charAt(0) : "";
  return `${first}${last}`;
}
