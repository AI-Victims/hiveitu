/**
 * İlan formu doğrulaması ve biçimlendirme. Sınırlar sözleşmedeki `ListingCreate` ile aynı;
 * sunucu yine de doğrular (422). Tarihler cihazın saat diliminde gösterilir.
 */
import type { components } from "@hiveitu/shared";

export type ListingCategory = components["schemas"]["ListingCategory"];
export type ListingCreate = components["schemas"]["ListingCreate"];

export const TITLE_MAX = 120;
export const PLACE_MAX = 200;
export const DESCRIPTION_MAX = 2000;
/** Sunucu UTC yılı bundan büyük zamanı reddeder (`listings/schemas.py` `MAX_YEAR`, #270). */
export const MAX_YEAR = 2100;
export const CAPACITY_MIN = 1;
export const CAPACITY_MAX = 100;

export const CATEGORY_OPTIONS: readonly { value: ListingCategory; label: string }[] = [
  { value: "sport", label: "Spor" },
  { value: "game", label: "Oyun" },
  { value: "other", label: "Diğer" },
];

export function categoryLabel(category: ListingCategory): string {
  return CATEGORY_OPTIONS.find((option) => option.value === category)?.label ?? category;
}

export interface ListingFormValues {
  category: ListingCategory;
  title: string;
  place: string;
  description: string;
  /** Metin kutusundan gelir; doğrulamada tam sayıya çevrilir. */
  capacity: string;
  startsAt: Date | null;
}

export type ListingFormErrors = Partial<Record<keyof ListingFormValues, string>>;

export function emptyListingForm(): ListingFormValues {
  return { category: "sport", title: "", place: "", description: "", capacity: "", startsAt: null };
}

function parseCapacity(value: string): number | null {
  const trimmed = value.trim();
  if (!/^\d+$/.test(trimmed)) return null;
  const capacity = Number(trimmed);
  return capacity >= CAPACITY_MIN && capacity <= CAPACITY_MAX ? capacity : null;
}

export function validateListingForm(values: ListingFormValues, now: Date): ListingFormErrors {
  const errors: ListingFormErrors = {};

  const title = values.title.trim();
  if (!title) errors.title = "Başlık girin.";
  else if (title.length > TITLE_MAX) errors.title = `Başlık en fazla ${TITLE_MAX} karakter olabilir.`;

  const place = values.place.trim();
  if (!place) errors.place = "Yer bilgisi girin.";
  else if (place.length > PLACE_MAX) errors.place = `Yer bilgisi en fazla ${PLACE_MAX} karakter olabilir.`;

  if (values.description.trim().length > DESCRIPTION_MAX) {
    errors.description = `Açıklama en fazla ${DESCRIPTION_MAX} karakter olabilir.`;
  }

  if (parseCapacity(values.capacity) === null) {
    errors.capacity = `Kapasite ${CAPACITY_MIN} ile ${CAPACITY_MAX} arasında bir tam sayı olmalı.`;
  }

  if (!values.startsAt) errors.startsAt = "Başlangıç tarihi ve saati seçin.";
  else if (values.startsAt.getTime() <= now.getTime()) errors.startsAt = "İlanın zamanı gelecekte olmalı.";
  else if (values.startsAt.getUTCFullYear() > MAX_YEAR) {
    errors.startsAt = `İlanın tarihi ${MAX_YEAR} yılından sonra olamaz.`;
  }

  return errors;
}

/** Doğrulanmış formu istek gövdesine çevirir; doğrulanmamış alanda değer uydurmaz, hata fırlatır. */
export function toListingCreate(values: ListingFormValues): ListingCreate {
  const capacity = parseCapacity(values.capacity);
  if (!values.startsAt || capacity === null) {
    throw new Error("toListingCreate yalnızca validateListingForm'dan geçmiş formla çağrılır");
  }
  return {
    category: values.category,
    title: values.title.trim(),
    place: values.place.trim(),
    description: values.description.trim(),
    capacity,
    starts_at: values.startsAt.toISOString(),
  };
}

const MONTHS = [
  "Ocak",
  "Şubat",
  "Mart",
  "Nisan",
  "Mayıs",
  "Haziran",
  "Temmuz",
  "Ağustos",
  "Eylül",
  "Ekim",
  "Kasım",
  "Aralık",
];
const WEEKDAYS = ["Pazar", "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi"];

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

function startOfDay(date: Date): number {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

/** "Bugün 18:00", "Yarın 09:05", "20 Aralık Pazar 14:00"; başka yıldaysa "5 Ocak 2027 Salı 14:00". */
export function formatDateTime(date: Date, now: Date): string {
  const clock = `${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
  const days = Math.round((startOfDay(date) - startOfDay(now)) / 86_400_000);
  if (days === 0) return `Bugün ${clock}`;
  if (days === 1) return `Yarın ${clock}`;
  const year = date.getFullYear() === now.getFullYear() ? "" : ` ${date.getFullYear()}`;
  return `${date.getDate()} ${MONTHS[date.getMonth()]}${year} ${WEEKDAYS[date.getDay()]} ${clock}`;
}

export function formatListingTime(iso: string, now: Date): string {
  return formatDateTime(new Date(iso), now);
}

/** Web'deki `remainingSpots` metniyle aynı. */
export function freeSpotsText(listing: { participant_count: number; capacity: number }): string {
  const free = listing.capacity - listing.participant_count;
  return free > 0 ? `${free} boş yer` : "Boş yer yok";
}

/** Açan kişi kapasiteye dahil değil (API). */
export function occupancyText(listing: { participant_count: number; capacity: number }): string {
  return `${listing.participant_count}/${listing.capacity} kişi`;
}
