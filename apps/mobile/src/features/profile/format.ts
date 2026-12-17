import type { Profile } from "./api";

type Badge = Profile["badges"][number];
type Listing = Profile["active_listings"][number];

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

function parse(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** Yerel tarih `gg.aa.yyyy`; Intl'e bağlı kalmamak için elle biçimlenir. */
export function formatDate(iso: string | null | undefined): string {
  const date = parse(iso);
  if (!date) return "";
  return `${pad2(date.getDate())}.${pad2(date.getMonth() + 1)}.${date.getFullYear()}`;
}

export function formatDateTime(iso: string): string {
  const date = parse(iso);
  if (!date) return "";
  return `${formatDate(iso)} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

const LISTING_CATEGORY: Record<Listing["category"], string> = {
  sport: "Spor",
  game: "Oyun",
  other: "Diğer",
};

export function badgeDetail(badge: Badge): string {
  const parts = [badge.kind === "location" ? "Konum rozeti" : "Aktivite rozeti"];
  const earned = formatDate(badge.earned_at);
  if (earned) parts.push(earned);
  if (badge.is_demo) parts.push("Demo");
  return parts.join(" · ");
}

export function listingDetail(listing: Listing): string {
  return [LISTING_CATEGORY[listing.category] ?? "Diğer", listing.place, formatDateTime(listing.starts_at)]
    .filter(Boolean)
    .join(" · ");
}
