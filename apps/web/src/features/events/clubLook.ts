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

/** `\p{L}` yerine: mobildeki Hermes'te güvenle çalışsın. */
function isLetterOrDigit(char: string): boolean {
  return /\d/.test(char) || char.toLowerCase() !== char.toUpperCase();
}

/**
 * İlk ve son kelimenin baş harfleri: "Müzik Kulübü" → "MK". Emoji ve işaretler sayılmaz. Baştaki
 * "İTÜ" (ya da "ITU") atlanır; yoksa "İTÜ … Kulübü" adlarının hepsi "İK" olurdu.
 */
export function clubInitials(name: string): string {
  const words = name
    .toLocaleUpperCase("tr-TR")
    .split(/\s+/)
    .map((word) => Array.from(word).filter(isLetterOrDigit).join(""))
    .filter(Boolean);
  if (words.length > 1 && /^[İI]T[ÜU]$/.test(words[0] ?? "")) words.shift();
  const first = words[0]?.charAt(0) ?? "?";
  const last = words.length > 1 ? words[words.length - 1]?.charAt(0) : "";
  return `${first}${last}`;
}
