/**
 * Slayt dokümanı seed'i (#44, T-05). Yalnızca üst bilgi: mock dosya içeriği sunmaz.
 */
import type { Schemas } from "../http.ts";

export const SEED_DOCUMENTS: readonly Schemas["DocumentOut"][] = [
  doc(601, 102, "Hafta 1: Diziler ve Bağlı Listeler", "blg223e-hafta1.pdf", 1_842_112, 38, "2026-11-02T10:00:00Z"),
  doc(602, 102, "Hafta 2: Yığın ve Kuyruk", "blg223e-hafta2.pdf", 1_204_551, 29, "2026-11-09T10:00:00Z"),
  doc(603, 102, "Hafta 5: AVL Ağaçları", "blg223e-hafta5.pdf", 2_310_004, 44, "2026-11-30T10:00:00Z", 2),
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
  document_version = 1,
): Schemas["DocumentOut"] {
  return {
    id,
    course_id,
    title,
    original_filename,
    size_bytes,
    page_count,
    document_version,
    created_at,
    updated_at: created_at,
  };
}

export interface SeedQuestion {
  qa_id: number;
  document_id: number;
  document_version: number;
  question_text: string;
  answer_text: string;
  page_refs: number[];
  is_not_covered: boolean;
  is_removed: boolean;
  ask_count: number;
  answer_version: number;
  created_at: string;
  last_asked_at: string;
}

export const SEED_QUESTIONS: readonly SeedQuestion[] = [
  {
    qa_id: 901,
    document_id: 603,
    document_version: 2,
    question_text: "AVL ağacında dengesizlik nasıl tespit edilir?",
    answer_text: "Her düğümde sol ve sağ alt ağaç yükseklikleri farkına (denge faktörü) bakılır; fark 1'i aşarsa düğüm dengesizdir.",
    page_refs: [12, 13],
    is_not_covered: false,
    is_removed: false,
    ask_count: 7,
    answer_version: 1,
    created_at: "2026-12-05T10:00:00Z",
    last_asked_at: "2026-12-15T18:20:00Z",
  },
  {
    qa_id: 902,
    document_id: 603,
    document_version: 2,
    question_text: "Çift rotasyon ne zaman gerekir?",
    answer_text: "Dengesizlik sol-sağ veya sağ-sol biçimindeyse önce alt düğümde, sonra kökte rotasyon yapılır.",
    page_refs: [20],
    is_not_covered: false,
    is_removed: false,
    ask_count: 3,
    answer_version: 1,
    created_at: "2026-12-06T11:00:00Z",
    last_asked_at: "2026-12-14T09:00:00Z",
  },
  {
    qa_id: 903,
    document_id: 603,
    document_version: 1,
    question_text: "Silme işleminin karmaşıklığı nedir?",
    answer_text: "O(log n).",
    page_refs: [31],
    is_not_covered: false,
    is_removed: false,
    ask_count: 5,
    answer_version: 1,
    created_at: "2026-11-30T12:00:00Z",
    last_asked_at: "2026-12-01T12:00:00Z",
  },
  {
    qa_id: 904,
    document_id: 601,
    document_version: 1,
    question_text: "Bağlı listede araya eleman ekleme maliyeti?",
    answer_text: "",
    page_refs: [],
    is_not_covered: false,
    is_removed: true,
    ask_count: 2,
    answer_version: 1,
    created_at: "2026-11-10T12:00:00Z",
    last_asked_at: "2026-11-12T12:00:00Z",
  },
  {
    qa_id: 905,
    document_id: 604,
    document_version: 1,
    question_text: "Fonksiyonel olmayan gereksinime örnek nedir?",
    answer_text: "Başarım, güvenlik ve kullanılabilirlik gibi sistemin nasıl çalışacağını belirleyen gereksinimlerdir.",
    page_refs: [8],
    is_not_covered: false,
    is_removed: false,
    ask_count: 4,
    answer_version: 1,
    created_at: "2026-11-20T12:00:00Z",
    last_asked_at: "2026-12-10T12:00:00Z",
  },
];
