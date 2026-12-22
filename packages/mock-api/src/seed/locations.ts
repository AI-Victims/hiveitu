/**
 * Kampüs konumları (#44). `services/api/app/modules/locations/seed.py`'deki Ayazağa listesinin
 * bir kısmı: ad, koordinat ve yarıçaplar oradan kopyalandı (Python import edilmez).
 */
import type { Schemas } from "../http.ts";

export const SEED_LOCATIONS: readonly Schemas["LocationOut"][] = [
  { id: 701, code: "mustafa-inan-kutuphanesi", name: "Mustafa İnan Kütüphanesi", category: "library", latitude: 41.103665, longitude: 29.021151, checkin_radius_m: 60 },
  { id: 702, code: "merkezi-derslik-a", name: "Merkezi Derslik A", category: "academic", latitude: 41.105556, longitude: 29.023471, checkin_radius_m: 60 },
  { id: 703, code: "merkezi-derslik-b", name: "Merkezi Derslik B", category: "academic", latitude: 41.102676, longitude: 29.028016, checkin_radius_m: 60 },
  { id: 704, code: "elektrik-elektronik", name: "Elektrik-Elektronik Fakültesi", category: "academic", latitude: 41.104043, longitude: 29.024711, checkin_radius_m: 80 },
  { id: 705, code: "bilgisayar-bilisim", name: "Bilgisayar ve Bilişim Fakültesi", category: "academic", latitude: 41.103184, longitude: 29.02584, checkin_radius_m: 60 },
  { id: 706, code: "insaat", name: "İnşaat Fakültesi", category: "academic", latitude: 41.104514, longitude: 29.018763, checkin_radius_m: 80 },
  { id: 707, code: "fen-edebiyat", name: "Fen-Edebiyat Fakültesi", category: "academic", latitude: 41.106767, longitude: 29.02523, checkin_radius_m: 70 },
  { id: 708, code: "ucak-uzay", name: "Uçak ve Uzay Bilimleri Fakültesi", category: "academic", latitude: 41.10131, longitude: 29.021624, checkin_radius_m: 70 },
];
