import type { Petition } from "./api";

export function makePetition(overrides: Partial<Petition> = {}): Petition {
  return {
    id: 1,
    type: "quota_increase",
    title: "BLG 101E kontenjanı artırılsın",
    body: "Kontenjan ilk gün doldu.",
    course_id: 10,
    course_code: "BLG 101E",
    course_name: "Bilgisayar Mühendisliğine Giriş",
    community_id: null,
    created_at: "2026-12-16T09:00:00Z",
    creator: { id: 7, full_name: "Ayşe Yılmaz" },
    my_signature: false,
    signature_count: 3,
    signature_threshold: null,
    ...overrides,
  };
}
