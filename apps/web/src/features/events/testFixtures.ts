import type { ClubOut, EventOut, LocationOut } from "./types";

/** Yerel saatle ISO üretir: testler hangi saat diliminde koşarsa koşsun aynı günü/saati verir. */
export function localIso(
  year: number,
  monthIndex: number,
  day: number,
  hour = 0,
  minute = 0,
): string {
  return new Date(year, monthIndex, day, hour, minute, 0, 0).toISOString();
}

export const LIBRARY: LocationOut = {
  id: 1,
  code: "mustafa-inan-kutuphanesi",
  name: "Mustafa İnan Kütüphanesi",
  category: "library",
  latitude: 41.1049,
  longitude: 29.0224,
  checkin_radius_m: 60,
};

export const STADIUM: LocationOut = {
  id: 2,
  code: "itu-stadyumu",
  name: "İTÜ Stadyumu",
  category: "sports",
  latitude: 41.1035,
  longitude: 29.0181,
  checkin_radius_m: 120,
};

export const MED: LocationOut = {
  id: 3,
  code: "merkezi-yemekhane",
  name: "Merkezi Yemekhane",
  category: "dining",
  latitude: 41.1061,
  longitude: 29.0249,
  checkin_radius_m: 50,
};

export const LOCATIONS: LocationOut[] = [LIBRARY, STADIUM, MED];

export const MANAGED_CLUB: ClubOut = { id: 10, name: "İTÜ ACM", can_manage: true };
export const OTHER_MANAGED_CLUB: ClubOut = { id: 11, name: "İTÜ Robotik", can_manage: true };
export const FOREIGN_CLUB: ClubOut = { id: 12, name: "İTÜ Satranç", can_manage: false };

export function toEventLocation(location: LocationOut): EventOut["location"] {
  return {
    id: location.id,
    name: location.name,
    latitude: location.latitude,
    longitude: location.longitude,
  };
}

export function makeEvent(overrides: Partial<EventOut> = {}): EventOut {
  return {
    id: 501,
    title: "Algoritma Atölyesi",
    description: "Dinamik programlama pratiği.",
    starts_at: localIso(2026, 11, 21, 10, 0),
    ends_at: localIso(2026, 11, 21, 12, 0),
    status: "active",
    club: { id: MANAGED_CLUB.id, name: MANAGED_CLUB.name },
    location: toEventLocation(LIBRARY),
    can_manage: false,
    created_at: localIso(2026, 11, 1, 9, 0),
    updated_at: localIso(2026, 11, 1, 9, 0),
    ...overrides,
  };
}
