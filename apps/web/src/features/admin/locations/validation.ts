import type { components } from "@hiveitu/shared";

export type Location = components["schemas"]["LocationOut"];
export type LocationCategory = components["schemas"]["LocationCategory"];
export type LocationCreate = components["schemas"]["LocationCreate"];
export type LocationUpdate = components["schemas"]["LocationUpdate"];

/** Sözleşmedeki sınırlar (`LocationCreate`). */
export const RADIUS_MIN = 10;
export const RADIUS_MAX = 500;
export const CODE_MAX = 48;
export const NAME_MAX = 120;
const CODE_PATTERN = /^[a-z0-9]+(-[a-z0-9]+)*$/;

export const CATEGORY_LABELS: Record<LocationCategory, string> = {
  academic: "Akademik",
  library: "Kütüphane",
  dining: "Yemek",
  sports: "Spor",
  social: "Sosyal",
  administration: "İdari",
  transport: "Ulaşım",
  research: "Araştırma",
};

export const CATEGORIES = Object.keys(CATEGORY_LABELS) as LocationCategory[];

export const MESSAGES = {
  code: "Küçük harf, rakam ve tire kullanın (ör. merkez-yemekhane).",
  name: `Ad en fazla ${NAME_MAX} karakter olabilir.`,
  latitude: "-90 ile 90 arasında bir sayı girin.",
  longitude: "-180 ile 180 arasında bir sayı girin.",
  radius: `${RADIUS_MIN} ile ${RADIUS_MAX} arasında bir tamsayı girin.`,
} as const;

export interface LocationForm {
  code: string;
  name: string;
  category: LocationCategory | "";
  latitude: string;
  longitude: string;
  radius: string;
}

export type FormErrors = Partial<Record<keyof LocationForm, string>>;

export const EMPTY_FORM: LocationForm = {
  code: "",
  name: "",
  category: "",
  latitude: "",
  longitude: "",
  radius: "",
};

export function toForm(location: Location): LocationForm {
  return {
    code: location.code,
    name: location.name,
    category: location.category,
    latitude: String(location.latitude),
    longitude: String(location.longitude),
    radius: String(location.checkin_radius_m),
  };
}

/** Türkçe klavyedeki ondalık virgülü de kabul eder. */
function parseDecimal(value: string, limit: number): number | null {
  const text = value.trim().replace(",", ".");
  if (!/^-?\d+(\.\d+)?$/.test(text)) return null;
  const n = Number(text);
  return n >= -limit && n <= limit ? n : null;
}

export function parseRadius(value: string): number | null {
  const text = value.trim();
  if (!/^\d+$/.test(text)) return null;
  const n = Number(text);
  return n >= RADIUS_MIN && n <= RADIUS_MAX ? n : null;
}

const isCategory = (value: string): value is LocationCategory => value in CATEGORY_LABELS;

/**
 * Formu doğrular. `errors` yalnızca doldurulmuş ama geçersiz alanları içerir (boş alan henüz hata
 * sayılmaz); `payload` ancak tüm alanlar dolu ve geçerliyse döner.
 */
export function validate(form: LocationForm): { errors: FormErrors; payload: LocationCreate | null } {
  const errors: FormErrors = {};
  const code = form.code.trim();
  const name = form.name.trim();
  const latitude = parseDecimal(form.latitude, 90);
  const longitude = parseDecimal(form.longitude, 180);
  const radius = parseRadius(form.radius);

  if (code && (code.length > CODE_MAX || !CODE_PATTERN.test(code))) errors.code = MESSAGES.code;
  if (name.length > NAME_MAX) errors.name = MESSAGES.name;
  if (form.latitude.trim() && latitude === null) errors.latitude = MESSAGES.latitude;
  if (form.longitude.trim() && longitude === null) errors.longitude = MESSAGES.longitude;
  if (form.radius.trim() && radius === null) errors.radius = MESSAGES.radius;

  const complete =
    code && name && isCategory(form.category) && latitude !== null && longitude !== null && radius !== null;
  if (Object.keys(errors).length > 0 || !complete) return { errors, payload: null };
  return {
    errors,
    payload: { code, name, category: form.category as LocationCategory, latitude, longitude, checkin_radius_m: radius },
  };
}

/** Düzenlemede yalnızca değişen alanlar gönderilir; `code` kalıcıdır, hiç gönderilmez. */
export function changedFields(original: Location, payload: LocationCreate): LocationUpdate {
  const update: LocationUpdate = {};
  if (payload.name !== original.name) update.name = payload.name;
  if (payload.category !== original.category) update.category = payload.category;
  if (payload.latitude !== original.latitude) update.latitude = payload.latitude;
  if (payload.longitude !== original.longitude) update.longitude = payload.longitude;
  if (payload.checkin_radius_m !== original.checkin_radius_m) update.checkin_radius_m = payload.checkin_radius_m;
  return update;
}
