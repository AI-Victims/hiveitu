/** Rozet testlerinin ortak verisi: `GET /badges` ve `POST /checkins` yanıtları. */
import type { Badge, BadgeCollection, CheckInResult } from "../api";

export type Result = { data?: unknown; error?: unknown; response: { status: number } };

export const BADGES = "/api/v1/badges";
export const CHECKINS = "/api/v1/checkins";

export function ok(data: unknown, status = 200): Result {
  return { data, response: { status } };
}

export function fail(status: number, code: string, message = "Sunucu mesajı", details = {}): Result {
  return { error: { error: { code, message, details } }, response: { status } };
}

export function locationBadge(id: number, name: string, overrides: Partial<Badge> = {}): Badge {
  return {
    kind: "location",
    name,
    location_id: id,
    category: "library",
    threshold: null,
    earned_at: null,
    is_demo: false,
    ...overrides,
  };
}

export function activityBadge(threshold: number, name: string, overrides: Partial<Badge> = {}): Badge {
  return {
    kind: "activity",
    name,
    location_id: null,
    category: null,
    threshold,
    earned_at: null,
    is_demo: false,
    ...overrides,
  };
}

export const EARNED_AT = new Date(2026, 11, 7, 9, 5).toISOString();

export function collection(overrides: Partial<BadgeCollection> = {}): BadgeCollection {
  return {
    demo_mode: false,
    visited_count: 1,
    location_badges: [
      locationBadge(1, "Mustafa İnan Kütüphanesi", { earned_at: EARNED_AT }),
      locationBadge(2, "İTÜ Stadyumu", { category: "sports" }),
      locationBadge(3, "Merkezi Yemekhane", { category: "dining" }),
    ],
    activity_badges: [
      activityBadge(1, "İlk Adım", { earned_at: EARNED_AT }),
      activityBadge(5, "Kampüs Gezgini"),
      activityBadge(10, "Kampüs Kâşifi"),
      activityBadge(23, "Ayazağa Ustası"),
    ],
    ...overrides,
  };
}

export function checkIn(overrides: Partial<CheckInResult> = {}): CheckInResult {
  return {
    location_id: 2,
    checked_in_at: new Date(2026, 11, 18, 10, 0).toISOString(),
    is_repeat: false,
    new_badges: [locationBadge(2, "İTÜ Stadyumu", { category: "sports", earned_at: EARNED_AT })],
    is_demo: false,
    ...overrides,
  };
}
