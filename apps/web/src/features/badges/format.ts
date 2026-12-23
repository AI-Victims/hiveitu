/** Rozet metinleri; mobildeki `features/badges/format.ts` ile aynı ifadeler (#373). */
import type { Badge } from "./api";

type Category = NonNullable<Badge["category"]>;

const CATEGORY: Record<Category, string> = {
  academic: "Akademik",
  library: "Kütüphane",
  dining: "Yemek",
  sports: "Spor",
  social: "Sosyal",
  administration: "İdari",
  transport: "Ulaşım",
  research: "Araştırma",
};

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** Yerel tarih `gg.aa.yyyy`. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return `${pad2(date.getDate())}.${pad2(date.getMonth() + 1)}.${date.getFullYear()}`;
}

function earnedText(badge: Badge): string {
  const parts = ["Kazanıldı"];
  const date = formatDate(badge.earned_at);
  if (date) parts.push(date);
  if (badge.is_demo) parts.push("Demo");
  return parts.join(" · ");
}

/** Lokasyon rozetinin alt satırı: kategori ve kazanılma durumu. */
export function locationBadgeDetail(badge: Badge): string {
  const category = badge.category ? CATEGORY[badge.category] : null;
  const status = badge.earned_at
    ? earnedText(badge)
    : "Henüz check-in yapılmadı";
  return [category, status].filter(Boolean).join(" · ");
}

/** Aktivite rozetinin alt satırı: kazanıldıysa tarih, değilse ilerleme. */
export function activityBadgeDetail(
  badge: Badge,
  visitedCount: number,
): string {
  if (badge.earned_at) return earnedText(badge);
  const threshold = badge.threshold ?? 0;
  return `${Math.min(visitedCount, threshold)}/${threshold} lokasyon`;
}

export function earnedCount(badges: Badge[]): number {
  return badges.filter((badge) => badge.earned_at).length;
}

export interface NextBadge {
  badge: Badge;
  /** Eşiği geçmeyen ziyaret sayısı. */
  visited: number;
  threshold: number;
  remaining: number;
}

/** Kazanılmamış en düşük eşikli aktivite rozeti; hepsi kazanıldıysa `null` (#463). */
export function nextActivityBadge(badges: Badge[], visitedCount: number): NextBadge | null {
  let next: NextBadge | null = null;
  for (const badge of badges) {
    const { threshold } = badge;
    if (badge.earned_at || !threshold || (next && next.threshold <= threshold)) continue;
    const visited = Math.min(visitedCount, threshold);
    next = { badge, visited, threshold, remaining: threshold - visited };
  }
  return next;
}

export function nextBadgeProgress({ visited, threshold, remaining }: NextBadge): string {
  return `${visited}/${threshold} lokasyon, ${remaining} lokasyon kaldı`;
}
