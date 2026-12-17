import type { components } from "@hiveitu/shared";

export type ListingCategory = components["schemas"]["ListingCategory"];
export type ListingStatus = components["schemas"]["ListingStatus"];
export type ListingOut = components["schemas"]["ListingOut"];
export type ListingCreate = components["schemas"]["ListingCreate"];
export type ListingUpdate = components["schemas"]["ListingUpdate"];
export type UserOut = components["schemas"]["UserOut"];

export const TITLE_MAX = 120;
export const DESCRIPTION_MAX = 2000;
export const PLACE_MAX = 200;
export const CAPACITY_MIN = 1;
export const CAPACITY_MAX = 100;
export const REPORT_REASON_MAX = 500;

export const CATEGORY_OPTIONS: ReadonlyArray<{ value: ListingCategory; label: string }> = [
  { value: "sport", label: "Spor" },
  { value: "game", label: "Oyun" },
  { value: "other", label: "Diğer" },
];

const CATEGORY_LABELS: Record<ListingCategory, string> = {
  sport: "Spor",
  game: "Oyun",
  other: "Diğer",
};

export function categoryLabel(category: ListingCategory): string {
  return CATEGORY_LABELS[category];
}

export function isListingCategory(value: string | null | undefined): value is ListingCategory {
  return value === "sport" || value === "game" || value === "other";
}

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

export function formatListingDateTime(isoUtc: string): string {
  const timestamp = Date.parse(isoUtc);
  if (Number.isNaN(timestamp)) {
    return isoUtc;
  }
  return new Intl.DateTimeFormat("tr-TR", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(timestamp));
}

export function toLocalDateTimeInput(isoUtc: string): string {
  const timestamp = Date.parse(isoUtc);
  if (Number.isNaN(timestamp)) {
    return "";
  }
  const date = new Date(timestamp);
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}T${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

const LOCAL_DATETIME_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/;

export function fromLocalDateTimeInput(localValue: string): string | null {
  const match = LOCAL_DATETIME_RE.exec(localValue.trim());
  if (!match) {
    return null;
  }
  const [, yearStr, monthStr, dayStr, hourStr, minuteStr, secondStr] = match;
  if (!yearStr || !monthStr || !dayStr || !hourStr || !minuteStr) {
    return null;
  }
  const year = Number(yearStr);
  const month = Number(monthStr);
  const day = Number(dayStr);
  const hour = Number(hourStr);
  const minute = Number(minuteStr);
  const second = Number(secondStr ?? "0");

  if (
    month < 1 ||
    month > 12 ||
    day < 1 ||
    day > 31 ||
    hour < 0 ||
    hour > 23 ||
    minute < 0 ||
    minute > 59 ||
    second < 0 ||
    second > 59
  ) {
    return null;
  }

  const date = new Date(year, month - 1, day, hour, minute, second, 0);
  if (
    Number.isNaN(date.getTime()) ||
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day ||
    date.getHours() !== hour ||
    date.getMinutes() !== minute ||
    date.getSeconds() !== second
  ) {
    return null;
  }
  return date.toISOString();
}

export function isListingStarted(startsAtIso: string, now: Date = new Date()): boolean {
  const timestamp = Date.parse(startsAtIso);
  return !Number.isNaN(timestamp) && timestamp <= now.getTime();
}

export function remainingSpots(listing: Pick<ListingOut, "capacity" | "participant_count">): number {
  return Math.max(0, listing.capacity - listing.participant_count);
}

export interface ListingFormValues {
  category: ListingCategory | "";
  title: string;
  place: string;
  startsAt: string;
  capacity: string;
  description: string;
}

export type ListingFormErrors = Partial<Record<keyof ListingFormValues, string>>;

export function defaultCreateFormValues(): ListingFormValues {
  return {
    category: "sport",
    title: "",
    place: "",
    startsAt: "",
    capacity: "4",
    description: "",
  };
}

export function listingToFormValues(listing: ListingOut): ListingFormValues {
  return {
    category: listing.category,
    title: listing.title,
    place: listing.place,
    startsAt: toLocalDateTimeInput(listing.starts_at),
    capacity: String(listing.capacity),
    description: listing.description,
  };
}

export interface ValidateListingOptions {
  now?: Date;
  minCapacity?: number;
}

export function validateListingForm(
  values: ListingFormValues,
  options: ValidateListingOptions = {},
): ListingFormErrors {
  const errors: ListingFormErrors = {};

  if (!isListingCategory(values.category)) {
    errors.category = "Kategori seçin.";
  }

  const title = values.title.trim();
  if (title.length === 0) {
    errors.title = "Başlık girin.";
  } else if (title.length > TITLE_MAX) {
    errors.title = `Başlık en fazla ${TITLE_MAX} karakter olabilir.`;
  }

  const place = values.place.trim();
  if (place.length === 0) {
    errors.place = "Yer bilgisi girin.";
  } else if (place.length > PLACE_MAX) {
    errors.place = `Yer bilgisi en fazla ${PLACE_MAX} karakter olabilir.`;
  }

  const description = values.description.trim();
  if (description.length > DESCRIPTION_MAX) {
    errors.description = `Açıklama en fazla ${DESCRIPTION_MAX} karakter olabilir.`;
  }

  const startsAtTrimmed = values.startsAt.trim();
  if (startsAtTrimmed.length === 0) {
    errors.startsAt = "Başlangıç tarihi ve saati seçin.";
  } else {
    const iso = fromLocalDateTimeInput(startsAtTrimmed);
    if (!iso) {
      errors.startsAt = "Geçerli bir tarih ve saat girin.";
    } else {
      const nowMs = (options.now ?? new Date()).getTime();
      if (Date.parse(iso) <= nowMs) {
        errors.startsAt = "İlanın zamanı gelecekte olmalıdır.";
      }
    }
  }

  const capacityRaw = values.capacity.trim();
  if (!/^\d+$/.test(capacityRaw)) {
    errors.capacity = "Geçerli bir kapasite sayısı girin.";
  } else {
    const capacity = Number(capacityRaw);
    if (!Number.isInteger(capacity) || capacity < CAPACITY_MIN || capacity > CAPACITY_MAX) {
      errors.capacity = `Kapasite ${CAPACITY_MIN} ile ${CAPACITY_MAX} arasında olmalıdır.`;
    } else if (options.minCapacity !== undefined && capacity < options.minCapacity) {
      errors.capacity = `Kapasite mevcut katılımcı sayısının (${options.minCapacity}) altına indirilemez.`;
    }
  }

  return errors;
}

export function toCreatePayload(values: ListingFormValues): ListingCreate {
  if (!isListingCategory(values.category)) {
    throw new Error("Geçersiz ilan kategorisi.");
  }
  const startsAtIso = fromLocalDateTimeInput(values.startsAt);
  if (!startsAtIso) {
    throw new Error("Geçersiz başlangıç tarihi.");
  }
  return {
    category: values.category,
    title: values.title.trim(),
    place: values.place.trim(),
    starts_at: startsAtIso,
    capacity: Number(values.capacity.trim()),
    description: values.description.trim(),
  };
}

export function toUpdatePayload(values: ListingFormValues, original: ListingOut): ListingUpdate {
  const payload: ListingUpdate = {};

  if (isListingCategory(values.category) && values.category !== original.category) {
    payload.category = values.category;
  }

  const title = values.title.trim();
  if (title !== original.title) {
    payload.title = title;
  }

  const place = values.place.trim();
  if (place !== original.place) {
    payload.place = place;
  }

  const description = values.description.trim();
  if (description !== original.description) {
    payload.description = description;
  }

  const capacityRaw = values.capacity.trim();
  if (/^\d+$/.test(capacityRaw)) {
    const capacity = Number(capacityRaw);
    if (Number.isInteger(capacity) && capacity !== original.capacity) {
      payload.capacity = capacity;
    }
  }

  const originalLocal = toLocalDateTimeInput(original.starts_at);
  if (values.startsAt.trim() !== originalLocal) {
    const startsAtIso = fromLocalDateTimeInput(values.startsAt);
    if (startsAtIso) {
      payload.starts_at = startsAtIso;
    }
  }

  return payload;
}

export function validateReportReason(reason: string): string | null {
  const trimmed = reason.trim();
  if (trimmed.length === 0) {
    return "Bildirim gerekçesini yazın.";
  }
  if (trimmed.length > REPORT_REASON_MAX) {
    return `Bildirim gerekçesi en fazla ${REPORT_REASON_MAX} karakter olabilir.`;
  }
  return null;
}
