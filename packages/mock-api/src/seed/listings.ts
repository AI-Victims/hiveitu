/**
 * Sosyal ilan seed'i (#44, T-07). Zamanlar sunucunun açıldığı ana göre verilir, böylece
 * demo ilanlar her zaman gelecektedir (başlamış ilanda katılma/düzenleme 409 döner).
 */
import type { Schemas } from "../http.ts";

export interface SeedListing {
  id: number;
  category: Schemas["ListingCategory"];
  title: string;
  description: string;
  place: string;
  starts_at: string;
  capacity: number;
  author_id: number;
  created_at: string;
  cancelled: boolean;
  removed: boolean;
}

const HOUR = 3_600_000;
const inHours = (hours: number): string =>
  new Date(Date.now() + hours * HOUR).toISOString().replace(/\.\d{3}Z$/, "Z");

export const SEED_LISTINGS: readonly SeedListing[] = [
  {
    id: 701,
    category: "sport",
    title: "Halı saha maçı",
    description: "Cumartesi akşamı 7 kişilik maç, seviye fark etmez.",
    place: "Ayazağa halı saha",
    starts_at: inHours(48),
    capacity: 9,
    author_id: 5,
    created_at: "2026-12-14T10:00:00Z",
    cancelled: false,
    removed: false,
  },
  {
    id: 702,
    category: "game",
    title: "Kutu oyunu akşamı",
    description: "Catan ve Codenames var, yeni gelenlere öğretiriz.",
    place: "Süleyman Demirel Kültür Merkezi kafe",
    starts_at: inHours(72),
    capacity: 5,
    author_id: 1,
    created_at: "2026-12-15T16:30:00Z",
    cancelled: false,
    removed: false,
  },
  {
    id: 703,
    category: "other",
    title: "Vize öncesi ortak çalışma",
    description: "BLG 223E vizesi için birlikte soru çözeceğiz.",
    place: "Mustafa İnan Kütüphanesi",
    starts_at: inHours(24),
    capacity: 6,
    author_id: 6,
    created_at: "2026-12-16T09:00:00Z",
    cancelled: false,
    removed: false,
  },
  {
    id: 704,
    category: "sport",
    title: "Sabah koşusu",
    description: "Plan değişti, iptal edildi.",
    place: "Stadyum pisti",
    starts_at: inHours(30),
    capacity: 4,
    author_id: 7,
    created_at: "2026-12-13T08:00:00Z",
    cancelled: true,
    removed: false,
  },
  {
    id: 705,
    category: "other",
    title: "Kaldırılan ilan",
    description: "Moderatör kaldırdı.",
    place: "Gizli",
    starts_at: inHours(60),
    capacity: 3,
    author_id: 7,
    created_at: "2026-12-12T08:00:00Z",
    cancelled: false,
    removed: true,
  },
];

/** `[kullanıcı, ilan]` katılımları. */
export const SEED_LISTING_PARTICIPANTS: readonly [number, number][] = [
  [1, 701],
  [6, 701],
  [2, 702],
  [3, 703],
  [5, 703],
];
