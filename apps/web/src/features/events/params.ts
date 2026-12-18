/** URL'deki `:eventId` parametresini pozitif tamsayıya çevirir; geçersizse `null`. */
export function parseEventId(raw: string | undefined): number | null {
  if (!raw || !/^\d+$/.test(raw)) {
    return null;
  }
  const value = Number(raw);
  return Number.isSafeInteger(value) && value > 0 ? value : null;
}
