/**
 * Demo hesaplar (#44). Kişiler uydurmadır; gerçek bir öğrenciye ait değildir.
 * Hepsinin şifresi `DEMO_PASSWORD`. Mock dışında hiçbir ortamda geçerli değildir.
 */
export const DEMO_PASSWORD = "hive-demo";

export interface SeedUser {
  id: number;
  email: string;
  full_name: string;
  roles: string[];
  /** Demo hesabı: konumsuz check-in yapabilir (FR-35, ADR-0010 §4). */
  demo_mode: boolean;
}

export const DEMO_USERS = {
  student: { id: 1, email: "ogrenci@itu.edu.tr", full_name: "Ece Arıkan", roles: ["student"], demo_mode: false },
  demo: { id: 2, email: "demo@itu.edu.tr", full_name: "Demo Öğrenci", roles: ["student"], demo_mode: true },
  moderator: {
    id: 3,
    email: "moderator@itu.edu.tr",
    full_name: "Kerem Yalçın",
    roles: ["student", "community_moderator"],
    demo_mode: false,
  },
  admin: { id: 4, email: "admin@itu.edu.tr", full_name: "Yönetici Hesap", roles: ["admin"], demo_mode: false },
} as const satisfies Record<string, SeedUser>;

/** İçerik yazarı olarak görünen diğer (giriş yapılabilen) uydurma öğrenciler. */
export const OTHER_USERS: readonly SeedUser[] = [
  { id: 5, email: "deniz.kaya@itu.edu.tr", full_name: "Deniz Kaya", roles: ["student"], demo_mode: false },
  { id: 6, email: "mert.sahin@itu.edu.tr", full_name: "Mert Şahin", roles: ["student"], demo_mode: false },
  { id: 7, email: "zeynep.aydin@itu.edu.tr", full_name: "Zeynep Aydın", roles: ["student"], demo_mode: false },
];

export const SEED_USERS: readonly SeedUser[] = [...Object.values(DEMO_USERS), ...OTHER_USERS];
