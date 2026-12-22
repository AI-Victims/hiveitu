/**
 * Dilekçe seed'i (#44, FR-13/14). `base_signatures` demo hesapların dışındaki imzalardır.
 */
import type { Schemas } from "../http.ts";

export interface SeedPetition {
  id: number;
  type: Schemas["PetitionOut"]["type"];
  course_id: number | null;
  course_code: string;
  course_name: string;
  creator_id: number;
  title: string;
  body: string;
  base_signatures: number;
  community_id: number | null;
  created_at: string;
}

/** Açılmayan ders dilekçelerinde dönen örnek eşik; ulaşılınca topluluk açılmaz. */
export const SIGNATURE_THRESHOLD = 50;

export const SEED_PETITIONS: readonly SeedPetition[] = [
  {
    id: 501,
    type: "quota_increase",
    course_id: 102,
    course_code: "BLG 223E",
    course_name: "Data Structures",
    creator_id: 5,
    title: "BLG 223E kontenjanı artırılsın",
    body: "Ders iki şubede de doldu; mezuniyet için zorunlu olduğundan kontenjanın artırılmasını talep ediyoruz.",
    base_signatures: 58,
    community_id: null,
    created_at: "2026-12-08T08:30:00Z",
  },
  {
    id: 502,
    type: "new_section",
    course_id: 105,
    course_code: "MAT 103E",
    course_name: "Mathematics I",
    creator_id: 7,
    title: "MAT 103E için akşam şubesi",
    body: "Çalışan öğrenciler için akşam saatlerinde yeni bir şube açılmasını istiyoruz.",
    base_signatures: 23,
    community_id: null,
    created_at: "2026-12-09T16:45:00Z",
  },
  {
    id: 503,
    type: "unoffered_course",
    course_id: null,
    course_code: "BLG 475E",
    course_name: "Software Quality and Testing",
    creator_id: 6,
    title: "BLG 475E bu dönem açılsın",
    body: "Ders iki dönemdir açılmıyor; seçmeli olarak açılmasını talep ediyoruz.",
    base_signatures: 41,
    community_id: null,
    created_at: "2026-12-11T12:10:00Z",
  },
  {
    id: 504,
    type: "quota_increase",
    course_id: 110,
    course_code: "BLG 454E",
    course_name: "Learning From Data",
    creator_id: 1,
    title: "BLG 454E kontenjanı",
    body: "Talep sayısı kontenjanın çok üstünde.",
    base_signatures: 12,
    community_id: null,
    created_at: "2026-12-12T09:00:00Z",
  },
];

/** `[kullanıcı, dilekçe]` imzaları. */
export const SEED_SIGNATURES: readonly [number, number][] = [
  [1, 501],
  [2, 502],
  [3, 501],
];
