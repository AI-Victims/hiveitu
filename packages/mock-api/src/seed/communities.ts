/**
 * Topluluk, başlık ve yorum seed'i (#44). Topluluklar derslere bağlıdır; bir ders topluluğu
 * dilekçe eşiğiyle de açılabilir (FR-36), bu yüzden her dersin topluluğu yoktur.
 */
export interface SeedCommunity {
  id: number;
  course_id: number | null;
  code: string;
  name: string;
  /** Demo hesapların dışındaki üye sayısı. */
  base_members: number;
}

export interface SeedThread {
  id: number;
  community_id: number;
  author_id: number;
  title: string;
  body: string;
  created_at: string;
}

export interface SeedComment {
  id: number;
  thread_id: number;
  author_id: number;
  body: string;
  created_at: string;
}

export const SEED_COMMUNITIES: readonly SeedCommunity[] = [
  { id: 201, course_id: 101, code: "BLG 102E", name: "Introduction to Scientific and Engineering Computation", base_members: 87 },
  { id: 202, course_id: 102, code: "BLG 223E", name: "Data Structures", base_members: 143 },
  { id: 203, course_id: 104, code: "BLG 411E", name: "Software Engineering", base_members: 96 },
  { id: 204, course_id: 105, code: "MAT 103E", name: "Mathematics I", base_members: 310 },
  { id: 205, course_id: 107, code: "FIZ 101E", name: "Physics I", base_members: 254 },
];

/** `[kullanıcı, topluluk]` üyelikleri. */
export const SEED_MEMBERSHIPS: readonly [number, number][] = [
  [1, 202],
  [1, 203],
  [2, 204],
  [3, 202],
  [3, 203],
  [5, 202],
  [6, 203],
  [7, 204],
];

/** `[kullanıcı, topluluk]` moderatörlükleri. */
export const SEED_MODERATORS: readonly [number, number][] = [[3, 202]];

export const SEED_THREADS: readonly SeedThread[] = [
  {
    id: 301,
    community_id: 202,
    author_id: 5,
    title: "Ödev 2: AVL ağacında silme",
    body: "Silmeden sonra dengeyi kökten mi aşağı doğru kontrol ediyoruz, yoksa silinen düğümden yukarı mı?",
    created_at: "2026-12-10T09:15:00Z",
  },
  {
    id: 302,
    community_id: 202,
    author_id: 3,
    title: "Vize konuları",
    body: "Hocanın duyurusuna göre vize heap'e kadar olan konuları kapsıyor.",
    created_at: "2026-12-11T14:40:00Z",
  },
  {
    id: 303,
    community_id: 203,
    author_id: 6,
    title: "Proje grubu arıyorum",
    body: "Dönem projesi için 2 kişi arıyoruz, backend tarafında deneyimi olan var mı?",
    created_at: "2026-12-12T18:05:00Z",
  },
  {
    id: 304,
    community_id: 204,
    author_id: 7,
    title: "Limit sorularında L'Hôpital",
    body: "Quizde L'Hôpital kullanmamıza izin var mı?",
    created_at: "2026-12-09T11:20:00Z",
  },
];

export const SEED_COMMENTS: readonly SeedComment[] = [
  {
    id: 401,
    thread_id: 301,
    author_id: 1,
    body: "Silinen düğümün ebeveyninden köke doğru çıkarak kontrol ediliyor.",
    created_at: "2026-12-10T10:02:00Z",
  },
  {
    id: 402,
    thread_id: 301,
    author_id: 3,
    body: "Evet, ve her adımda yüksekliği güncellemeyi unutmayın.",
    created_at: "2026-12-10T10:30:00Z",
  },
  {
    id: 403,
    thread_id: 304,
    author_id: 2,
    body: "Geçen dönem izin vardı, yine de bir sorayım.",
    created_at: "2026-12-09T12:00:00Z",
  },
];

export interface SeedAnnouncement {
  id: number;
  community_id: number;
  author_id: number;
  title: string;
  body: string;
  created_at: string;
}

export const SEED_ANNOUNCEMENTS: readonly SeedAnnouncement[] = [
  {
    id: 801,
    community_id: 202,
    author_id: 3,
    title: "Ara sınav tarihi",
    body: "Ara sınav 20 Aralık'ta 10.00'da, kapsam heap'e kadar.",
    created_at: "2026-12-11T15:00:00Z",
  },
  {
    id: 802,
    community_id: 202,
    author_id: 3,
    title: "Ödev 2 süresi uzatıldı",
    body: "Ödev 2 teslimi bir gün uzatıldı.",
    created_at: "2026-12-12T09:30:00Z",
  },
  {
    id: 803,
    community_id: 203,
    author_id: 6,
    title: "Proje sunumları",
    body: "Sunum sırası haftaya duyurulacak.",
    created_at: "2026-12-13T12:00:00Z",
  },
];
