import type { CourseSummary, PetitionCreate, PetitionType } from "./api";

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

export function isCatalogType(type: PetitionType): boolean {
  return type !== "unoffered_course";
}

function normalizeCode(raw: string): string {
  return raw.split(/\s+/).filter(Boolean).join(" ").toLocaleUpperCase("tr-TR");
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

  if (isCatalogType(form.type)) {
    if (!form.course) errors.course = "Katalogdan bir ders seçin.";
  } else {
    const code = normalizeCode(form.courseCode);
    const name = form.courseName.trim();
    if (!COURSE_CODE_RE.test(code)) errors.courseCode = "Geçerli bir ders kodu girin (ör. BLG 999E).";
    if (!name) errors.courseName = "Ders adı gerekli.";
    else if (name.length > LIMITS.courseName)
      errors.courseName = `En fazla ${LIMITS.courseName} karakter.`;
  }

  if (Object.keys(errors).length > 0) return { ok: false, errors };

  const value: PetitionCreate =
    isCatalogType(form.type) && form.course
      ? { type: form.type, course_id: form.course.id, title, body }
      : {
          type: form.type,
          course_code: normalizeCode(form.courseCode),
          course_name: form.courseName.trim(),
          title,
          body,
        };
  return { ok: true, value };
}
