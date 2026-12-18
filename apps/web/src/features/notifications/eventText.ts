/**
 * Bildirimin Türkçe metni (FR-36) ve tıklanınca açılacak sayfa. Metinler mobil uygulamayla
 * aynıdır (`apps/mobile/src/features/notifications/eventText.ts`). Başlık, olay anındaki
 * kopyadır; moderatör içeriği kaldırınca silinir (`target_title: null`), o zaman genel ifade
 * kullanılır.
 */
import type { Notification } from "./api";

const UNKNOWN_ACTOR = "Bir kullanıcı";

/** `"Başlık" …` ya da başlık yoksa verilen genel ifade. */
function named(title: string | null | undefined, quoted: (t: string) => string, generic: string) {
  return title ? quoted(`"${title}"`) : generic;
}

const REMOVED_SUBJECT: Partial<Record<Notification["target_type"], string>> = {
  thread: "Konunuz",
  comment: "Yorumunuz",
  answer: "Cevabınız",
  listing: "İlanınız",
};

export function notificationText(n: Notification): string {
  const actor = n.actor?.full_name ?? UNKNOWN_ACTOR;
  const title = n.target_title;

  switch (n.event_type) {
    case "thread_reply":
      return `${actor} ${named(title, (t) => `${t} konunuza`, "konunuza")} yorum yaptı.`;
    case "group_invitation":
      return `${actor} sizi ${named(title, (t) => `${t} çalışma grubuna`, "bir çalışma grubuna")} davet etti.`;
    case "group_join_request":
      return `${actor} ${named(title, (t) => `${t} çalışma grubunuza`, "çalışma grubunuza")} katılmak istiyor.`;
    case "group_request_decision":
      return `${named(title, (t) => `${t} çalışma grubuna`, "Çalışma grubuna")} katılma isteğiniz yanıtlandı.`;
    case "group_request_accepted":
      return `${named(title, (t) => `${t} çalışma grubuna`, "Çalışma grubuna")} katılma isteğiniz kabul edildi.`;
    case "group_request_rejected":
      return `${named(title, (t) => `${t} çalışma grubuna`, "Çalışma grubuna")} katılma isteğiniz reddedildi.`;
    case "group_removed":
      return `${named(title, (t) => `${t} çalışma grubundan`, "Bir çalışma grubundan")} çıkarıldınız.`;
    case "petition_community_created":
      return `İmzaladığınız dilekçe yeterli imzaya ulaştı: ${named(title, (t) => `${t} topluluğu`, "topluluk")} açıldı.`;
    case "content_removed":
      return `${REMOVED_SUBJECT[n.target_type] ?? "İçeriğiniz"} moderatör tarafından kaldırıldı.`;
    case "listing_joined":
      return `${actor} ${named(title, (t) => `${t} ilanınıza`, "ilanınıza")} katıldı.`;
    case "listing_left":
      return `${actor} ${named(title, (t) => `${t} ilanınızdan`, "ilanınızdan")} ayrıldı.`;
    case "listing_updated":
      return `Katıldığınız ${named(title, (t) => `${t} ilanı`, "bir ilan")} güncellendi.`;
    case "listing_cancelled":
      return `Katıldığınız ${named(title, (t) => `${t} ilanı`, "bir ilan")} iptal edildi.`;
    case "badge_earned":
      return `${named(title, (t) => `${t} rozetini`, "Yeni bir rozet")} kazandınız.`;
    default:
      return "Yeni bir bildiriminiz var.";
  }
}

/**
 * Bildirime tıklanınca gidilecek yer:
 * - `path`: doğrudan açılacak web adresi,
 * - `thread`: konu sayfası; topluluk kimliği önce API'den bulunur,
 * - `null`: web'de karşılığı olmayan ya da artık açılamayan hedef; yalnızca okundu işaretlenir.
 */
export type NotificationTarget =
  | { kind: "path"; to: string }
  | { kind: "thread"; threadId: number }
  | null;

export function notificationTarget(n: Notification): NotificationTarget {
  // Kaldırılan içerik açılamaz; gruptan çıkarılan kişi grubu göremez.
  if (n.event_type === "content_removed" || n.event_type === "group_removed") {
    return null;
  }
  switch (n.target_type) {
    case "thread":
      return { kind: "thread", threadId: n.target_id };
    case "study_group":
      return { kind: "path", to: `/study-groups/${n.target_id}` };
    case "community":
      return { kind: "path", to: `/communities/${n.target_id}` };
    case "listing":
      return { kind: "path", to: `/listings/${n.target_id}` };
    case "badge":
      return { kind: "path", to: "/profile" };
    default:
      return null;
  }
}

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** Yerel saatle `gg.aa.yyyy ss:dd`; Intl'e bağlı kalmamak için elle biçimlenir. */
export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return `${pad2(date.getDate())}.${pad2(date.getMonth() + 1)}.${date.getFullYear()} ${pad2(
    date.getHours(),
  )}:${pad2(date.getMinutes())}`;
}
