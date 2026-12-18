import type { ProfileBadge } from "./api";

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** Yerel tarih `gg.aa.yyyy`; Intl'e bağlı kalmamak için elle biçimlenir. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) {
    return "";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return `${pad2(date.getDate())}.${pad2(date.getMonth() + 1)}.${date.getFullYear()}`;
}

/** Mobildeki profil ekranıyla aynı: "Konum rozeti · 12.12.2026 · Demo". */
export function badgeDetail(badge: ProfileBadge): string {
  const parts = [badge.kind === "location" ? "Konum rozeti" : "Aktivite rozeti"];
  const earned = formatDate(badge.earned_at);
  if (earned) {
    parts.push(earned);
  }
  if (badge.is_demo) {
    parts.push("Demo");
  }
  return parts.join(" · ");
}

export function badgeKey(badge: ProfileBadge): string {
  return `${badge.kind}-${badge.location_id ?? badge.threshold ?? badge.name}`;
}
