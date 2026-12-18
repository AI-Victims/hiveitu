/** Rozet ekranlarının metinleri. Tarih biçimi profil ekranıyla aynı (`gg.aa.yyyy`). */
import type { Badge, CheckInResult } from "./api";
import type { LocationErrorKind } from "./location";

type Category = NonNullable<Badge["category"]>;

const CATEGORY: Record<Category, string> = {
  academic: "Akademik",
  library: "Kütüphane",
  dining: "Yemek",
  sports: "Spor",
  social: "Sosyal",
  administration: "İdari",
  transport: "Ulaşım",
  research: "Araştırma",
};

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** Yerel tarih `gg.aa.yyyy`; Intl'e bağlı kalmamak için elle biçimlenir. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return `${pad2(date.getDate())}.${pad2(date.getMonth() + 1)}.${date.getFullYear()}`;
}

function earnedText(badge: Badge): string {
  const parts = ["Kazanıldı"];
  const date = formatDate(badge.earned_at);
  if (date) parts.push(date);
  if (badge.is_demo) parts.push("Demo");
  return parts.join(" · ");
}

/** Lokasyon rozetinin alt satırı: kategori ve kazanılma durumu. */
export function locationBadgeDetail(badge: Badge): string {
  const category = badge.category ? CATEGORY[badge.category] : null;
  const status = badge.earned_at ? earnedText(badge) : "Henüz check-in yapılmadı";
  return [category, status].filter(Boolean).join(" · ");
}

/** Aktivite rozetinin alt satırı: kazanıldıysa tarih, değilse ilerleme. */
export function activityBadgeDetail(badge: Badge, visitedCount: number): string {
  if (badge.earned_at) return earnedText(badge);
  const threshold = badge.threshold ?? 0;
  return `${Math.min(visitedCount, threshold)}/${threshold} lokasyon`;
}

export const DEMO_BANNER = "Demo modu açık: check-in, konumunuz okunmadan seçtiğiniz lokasyonda yapılır.";

export const LOCATION_NOTE = "Konumunuz yalnızca check-in düğmesine bastığınızda bir kez okunur ve saklanmaz.";

/** Check-in sonucunun uyarı başlığı ve metni. */
export function checkInResultText(result: CheckInResult, locationName: string): { title: string; message: string } {
  if (result.is_repeat) {
    return {
      title: "Bugün zaten check-in yaptınız",
      message: `${locationName} için bugünkü check-in'iniz kayıtlı. Yarın tekrar gelebilirsiniz.`,
    };
  }
  const title = result.is_demo ? "Check-in yapıldı (demo)" : "Check-in yapıldı";
  const names = result.new_badges.map((badge) => badge.name);
  const message =
    names.length > 0 ? `Kazandığınız rozetler: ${names.join(", ")}` : `${locationName} için check-in kaydedildi.`;
  return { title, message };
}

export const LOCATION_ERROR: Record<LocationErrorKind, { title: string; message: string }> = {
  services_off: {
    title: "Konum kapalı",
    message: "Konum servisleri kapalı. Check-in için cihazın konumunu açın.",
  },
  denied: {
    title: "Konum izni gerekiyor",
    message: "Check-in için konum izni gerekiyor. Konumunuz yalnızca check-in anında bir kez okunur ve saklanmaz.",
  },
  blocked: {
    title: "Konum izni gerekiyor",
    message:
      "Konum izni kapalı. Check-in için ayarlardan uygulamaya konum izni verin. Konumunuz yalnızca check-in anında bir kez okunur ve saklanmaz.",
  },
  imprecise: {
    title: "Kesin konum gerekiyor",
    message: "Check-in için kesin konum izni gerekiyor. Ayarlardan uygulamaya kesin konum izni verin.",
  },
  unavailable: {
    title: "Konum alınamadı",
    message: "Konumunuz alınamadı. Açık bir alanda tekrar deneyin.",
  },
};
