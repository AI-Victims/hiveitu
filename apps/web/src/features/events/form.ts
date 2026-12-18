import type { ClubOut, EventCreate, EventOut, EventUpdate } from "./types";

export const TITLE_MAX = 200;
export const DESCRIPTION_MAX = 2000;
/** API ile aynı ürün kararı (#270): UTC'ye çevrilmiş zaman 2100 yılından sonra olamaz. */
export const MAX_YEAR = 2100;
/** `datetime-local` seçicisinin üst sınırı (yerel saat). */
export const MAX_DATETIME_LOCAL = `${MAX_YEAR}-12-31T23:59`;
const AFTER_MAX_YEAR = `Etkinlik tarihi ${MAX_YEAR} yılından sonra olamaz.`;

function isAfterMaxYear(iso: string): boolean {
  return new Date(iso).getUTCFullYear() > MAX_YEAR;
}

export interface EventFormValues {
  clubId: string;
  locationId: string;
  title: string;
  description: string;
  startsAt: string;
  endsAt: string;
}

export type EventFormErrors = Partial<Record<keyof EventFormValues, string>>;

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** ISO → `datetime-local` alanı değeri (yerel saat, "YYYY-MM-DDTHH:mm"). */
export function toLocalDateTimeInput(isoUtc: string): string {
  const timestamp = Date.parse(isoUtc);
  if (Number.isNaN(timestamp)) {
    return "";
  }
  const date = new Date(timestamp);
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}T${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
}

const LOCAL_DATETIME_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/;

/** `datetime-local` değeri → ISO (UTC). Geçersiz veya var olmayan tarih için `null`. */
export function fromLocalDateTimeInput(localValue: string): string | null {
  const match = LOCAL_DATETIME_RE.exec(localValue.trim());
  if (!match) {
    return null;
  }
  const [year, month, day, hour, minute, second] = match
    .slice(1)
    .map((part) => Number(part ?? "0")) as [number, number, number, number, number, number];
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

/** Yalnızca tek bir kulüp yönetilebiliyorsa o kulüp hazır seçili gelir. */
export function emptyEventFormValues(manageableClubs: ClubOut[]): EventFormValues {
  const only = manageableClubs.length === 1 ? manageableClubs[0] : undefined;
  return {
    clubId: only ? String(only.id) : "",
    locationId: "",
    title: "",
    description: "",
    startsAt: "",
    endsAt: "",
  };
}

export function eventToFormValues(event: EventOut): EventFormValues {
  return {
    clubId: String(event.club.id),
    locationId: String(event.location.id),
    title: event.title,
    description: event.description,
    startsAt: toLocalDateTimeInput(event.starts_at),
    endsAt: toLocalDateTimeInput(event.ends_at),
  };
}

function isPositiveId(value: string): boolean {
  return /^\d+$/.test(value) && Number(value) > 0;
}

export function validateEventForm(
  values: EventFormValues,
  options: { requireClub?: boolean } = {},
): EventFormErrors {
  const errors: EventFormErrors = {};
  const requireClub = options.requireClub ?? true;

  if (requireClub && !isPositiveId(values.clubId)) {
    errors.clubId = "Kulüp seçin.";
  }
  if (!isPositiveId(values.locationId)) {
    errors.locationId = "Lokasyon seçin.";
  }

  const title = values.title.trim();
  if (title.length === 0) {
    errors.title = "Başlık girin.";
  } else if (title.length > TITLE_MAX) {
    errors.title = `Başlık en fazla ${TITLE_MAX} karakter olabilir.`;
  }

  if (values.description.trim().length > DESCRIPTION_MAX) {
    errors.description = `Açıklama en fazla ${DESCRIPTION_MAX} karakter olabilir.`;
  }

  let startsAtIso: string | null = null;
  if (values.startsAt.trim().length === 0) {
    errors.startsAt = "Başlangıç tarihi ve saati seçin.";
  } else {
    startsAtIso = fromLocalDateTimeInput(values.startsAt);
    if (!startsAtIso) {
      errors.startsAt = "Geçerli bir tarih ve saat girin.";
    } else if (isAfterMaxYear(startsAtIso)) {
      errors.startsAt = AFTER_MAX_YEAR;
    }
  }

  if (values.endsAt.trim().length === 0) {
    errors.endsAt = "Bitiş tarihi ve saati seçin.";
  } else {
    const endsAtIso = fromLocalDateTimeInput(values.endsAt);
    if (!endsAtIso) {
      errors.endsAt = "Geçerli bir tarih ve saat girin.";
    } else if (isAfterMaxYear(endsAtIso)) {
      errors.endsAt = AFTER_MAX_YEAR;
    } else if (startsAtIso && Date.parse(endsAtIso) <= Date.parse(startsAtIso)) {
      errors.endsAt = "Bitiş, başlangıçtan sonra olmalı.";
    }
  }

  return errors;
}

function requireIso(localValue: string): string {
  const iso = fromLocalDateTimeInput(localValue);
  if (!iso) {
    throw new Error("Geçersiz tarih.");
  }
  return iso;
}

/** Doğrulanmış form değerlerinden `POST /events` gövdesi (kırpılmış metinler, ISO tarihler). */
export function toCreatePayload(values: EventFormValues): EventCreate {
  return {
    club_id: Number(values.clubId),
    location_id: Number(values.locationId),
    title: values.title.trim(),
    description: values.description.trim(),
    starts_at: requireIso(values.startsAt),
    ends_at: requireIso(values.endsAt),
  };
}

/** Yalnızca değişen alanlarla `PATCH /events/{id}` gövdesi. Kulüp değiştirilemez. */
export function toUpdatePayload(values: EventFormValues, original: EventOut): EventUpdate {
  const payload: EventUpdate = {};

  const title = values.title.trim();
  if (title !== original.title) {
    payload.title = title;
  }

  const description = values.description.trim();
  if (description !== original.description) {
    payload.description = description;
  }

  if (isPositiveId(values.locationId) && Number(values.locationId) !== original.location.id) {
    payload.location_id = Number(values.locationId);
  }

  if (values.startsAt.trim() !== toLocalDateTimeInput(original.starts_at)) {
    const iso = fromLocalDateTimeInput(values.startsAt);
    if (iso) {
      payload.starts_at = iso;
    }
  }

  if (values.endsAt.trim() !== toLocalDateTimeInput(original.ends_at)) {
    const iso = fromLocalDateTimeInput(values.endsAt);
    if (iso) {
      payload.ends_at = iso;
    }
  }

  return payload;
}
