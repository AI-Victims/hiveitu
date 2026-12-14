/**
 * Slayt dokümanı seed'i (#44, T-05). Yalnızca üst bilgi: mock dosya içeriği sunmaz.
 */
import type { Schemas } from "../http.ts";

export const SEED_DOCUMENTS: readonly Schemas["DocumentOut"][] = [
  doc(601, 102, "Hafta 1: Diziler ve Bağlı Listeler", "blg223e-hafta1.pdf", 1_842_112, 38, "2026-11-02T10:00:00Z"),
  doc(602, 102, "Hafta 2: Yığın ve Kuyruk", "blg223e-hafta2.pdf", 1_204_551, 29, "2026-11-09T10:00:00Z"),
  doc(603, 102, "Hafta 5: AVL Ağaçları", "blg223e-hafta5.pdf", 2_310_004, 44, "2026-11-30T10:00:00Z"),
  doc(604, 104, "Gereksinim Mühendisliği", "blg411e-gereksinim.pdf", 3_002_118, 52, "2026-11-05T13:00:00Z"),
  doc(605, 105, "Limit ve Süreklilik", "mat103e-limit.pdf", 987_340, 21, "2026-11-03T09:00:00Z"),
];

function doc(
  id: number,
  course_id: number,
  title: string,
  original_filename: string,
  size_bytes: number,
  page_count: number,
  created_at: string,
): Schemas["DocumentOut"] {
  return {
    id,
    course_id,
    title,
    original_filename,
    size_bytes,
    page_count,
    document_version: 1,
    created_at,
    updated_at: created_at,
  };
}
