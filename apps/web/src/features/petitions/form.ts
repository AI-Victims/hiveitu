import {
  PETITION_TYPE_LABELS,
  type CourseSummary,
  type PetitionCreate,
  type PetitionDraft,
  type PetitionDraftIn,
  type PetitionType,
} from "./api";
import { PetitionApiError } from "./errors";

/** Sınırlar backend `PetitionCreate` / `PetitionDraftIn` ile aynıdır. */
export const LIMITS = {
  title: 200,
  body: 5000,
  reason: 1000,
  courseName: 200,
} as const;

const COURSE_CODE_RE = /^[A-ZÇĞİÖŞÜ]{2,4}\s*\d{3}[A-Z]?$/;

export interface PetitionFormState {
  type: PetitionType;
  course: CourseSummary | null;
  courseCode: string;
  courseName: string;
  reason: string;
  title: string;
  body: string;
}

export type PetitionFormErrors = Partial<Record<keyof PetitionFormState, string>>;

export const emptyPetitionForm: PetitionFormState = {
  type: "quota_increase",
  course: null,
  courseCode: "",
  courseName: "",
  reason: "",
  title: "",
  body: "",
};

/** `?type=` ile tür önceden seçilebilir (ör. katalogda olmayan ders için). */
export function initialPetitionForm(type: string | null): PetitionFormState {
  const known = type !== null && Object.hasOwn(PETITION_TYPE_LABELS, type);
  return known ? { ...emptyPetitionForm, type: type as PetitionType } : emptyPetitionForm;
}

export function isCatalogType(type: PetitionType): boolean {
  return type !== "unoffered_course";
}

function normalizeCode(raw: string): string {
  return raw.split(/\s+/).filter(Boolean).join(" ").toLocaleUpperCase("tr-TR");
}

/** Geçerliyse normalize edilmiş ders kodu, değilse `null`. */
export function validCourseCode(raw: string): string | null {
  const code = normalizeCode(raw);
  return COURSE_CODE_RE.test(code) ? code : null;
}

function validateCourse(form: PetitionFormState): PetitionFormErrors {
  const errors: PetitionFormErrors = {};
  if (isCatalogType(form.type)) {
    if (!form.course) errors.course = "Katalogdan bir ders seçin.";
    return errors;
  }
  const name = form.courseName.trim();
  if (!validCourseCode(form.courseCode)) errors.courseCode = "Geçerli bir ders kodu girin (ör. BLG 999E).";
  if (!name) errors.courseName = "Ders adı gerekli.";
  else if (name.length > LIMITS.courseName)
    errors.courseName = `En fazla ${LIMITS.courseName} karakter.`;
  return errors;
}

function courseFields(form: PetitionFormState) {
  return isCatalogType(form.type) && form.course
    ? { type: form.type, course_id: form.course.id }
    : {
        type: form.type,
        course_code: normalizeCode(form.courseCode),
        course_name: form.courseName.trim(),
      };
}

/** Formu doğrular; geçerliyse API gövdesini, değilse alan hatalarını döner. */
export function buildPetitionCreate(
  form: PetitionFormState,
): { ok: true; value: PetitionCreate } | { ok: false; errors: PetitionFormErrors } {
  const errors: PetitionFormErrors = {};
  const title = form.title.trim();
  const body = form.body.trim();

  if (!title) errors.title = "Başlık gerekli.";
  else if (title.length > LIMITS.title) errors.title = `En fazla ${LIMITS.title} karakter.`;
  if (!body) errors.body = "Dilekçe metni gerekli.";
  else if (body.length > LIMITS.body) errors.body = `En fazla ${LIMITS.body} karakter.`;

  Object.assign(errors, validateCourse(form));

  if (Object.keys(errors).length > 0) return { ok: false, errors };

  const value: PetitionCreate = { ...courseFields(form), title, body };
  return { ok: true, value };
}

/** AI taslağı için yalnızca tür, ders ve gerekçe gerekir (FR-15). */
export function buildDraftInput(
  form: PetitionFormState,
): { ok: true; value: PetitionDraftIn } | { ok: false; errors: PetitionFormErrors } {
  const errors = validateCourse(form);
  const reason = form.reason.trim();
  if (!reason) errors.reason = "Taslak için gerekçe yazın.";
  else if (reason.length > LIMITS.reason) errors.reason = `En fazla ${LIMITS.reason} karakter.`;

  if (Object.keys(errors).length > 0) return { ok: false, errors };
  return { ok: true, value: { ...courseFields(form), reason } };
}

/** Taslak başlık ve metni forma yazar; kullanıcı yayımlamadan önce düzenleyebilir. */
export function applyDraft(form: PetitionFormState, draft: PetitionDraft): PetitionFormState {
  return { ...form, title: draft.title, body: draft.body };
}

const API_FIELD_TO_FORM: Record<string, keyof PetitionFormState> = {
  type: "type",
  course_id: "course",
  course_code: "courseCode",
  course_name: "courseName",
  reason: "reason",
  title: "title",
  body: "body",
};

function fieldMessage(type: string): string {
  if (type === "missing" || type === "string_too_short") return "Bu alan gerekli.";
  if (type === "string_too_long") return "Bu alan çok uzun.";
  return "Geçersiz değer.";
}

export interface ApiFeedback {
  /** Alan altında gösterilecek hatalar. */
  fields: PetitionFormErrors;
  /** Alana bağlanamayan hata. */
  message: string | null;
  /** 503: yapay zekâ kullanılamıyor, elle yazmaya devam edilir. */
  manualFallback: boolean;
}

/**
 * API hatasını forma bağlar: 409 (PETITION_DUPLICATE_COURSE) / 404 ders alanına,
 * COURSE_IN_CATALOG ders koduna, diğer 422'ler ilgili alanlara, 503 elle yazmaya.
 */
export function apiFeedback(error: Error | null, type: PetitionType): ApiFeedback | null {
  if (!error) return null;
  if (!(error instanceof PetitionApiError)) {
    return { fields: {}, message: error.message, manualFallback: false };
  }
  const courseField: keyof PetitionFormState = isCatalogType(type) ? "course" : "courseCode";

  if (error.status === 503) {
    return {
      fields: {},
      message:
        "Yapay zekâ şu an taslak oluşturamıyor. Dilekçeyi aşağıdaki alanlara elle yazmaya devam edebilirsiniz.",
      manualFallback: true,
    };
  }
  if (error.status === 409 || error.status === 404) {
    return { fields: { [courseField]: error.message }, message: null, manualFallback: false };
  }
  if (error.code === "COURSE_IN_CATALOG") {
    return { fields: { courseCode: error.message }, message: null, manualFallback: false };
  }
  if (error.status === 422) {
    const fields: PetitionFormErrors = {};
    const general: string[] = [];
    const raw = (error.details?.fields ?? []) as { loc?: unknown[]; msg?: string; type?: string }[];
    for (const item of raw) {
      const loc = item.loc ?? [];
      const key = loc.length >= 2 ? API_FIELD_TO_FORM[String(loc[loc.length - 1])] : undefined;
      if (key) fields[key] ??= fieldMessage(item.type ?? "");
      else if (item.msg) general.push(item.msg.replace(/^Value error,\s*/, ""));
    }
    const message =
      general.length > 0
        ? general.join(" ")
        : Object.keys(fields).length > 0
          ? null
          : "Gönderilen bilgileri kontrol edin.";
    return { fields, message, manualFallback: false };
  }
  return { fields: {}, message: error.message, manualFallback: false };
}
