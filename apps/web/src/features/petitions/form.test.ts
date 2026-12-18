import { describe, expect, it } from "vitest";

import { PetitionApiError } from "./api";
import {
  apiFeedback,
  applyDraft,
  buildDraftInput,
  buildPetitionCreate,
  emptyPetitionForm,
  initialPetitionForm,
} from "./form";

const course = { id: 10, code: "BLG 101E", name: "Giriş", demand_count: 0, instructors: [] };

describe("buildPetitionCreate", () => {
  it("katalog dilekçesi course_id ile gönderilir", () => {
    const result = buildPetitionCreate({
      ...emptyPetitionForm,
      type: "new_section",
      course,
      courseCode: "yok sayılır",
      title: "  Yeni şube  ",
      body: " Metin ",
    });

    expect(result).toEqual({
      ok: true,
      value: { type: "new_section", course_id: 10, title: "Yeni şube", body: "Metin" },
    });
  });

  it("açılmayan ders kod ve adla gönderilir, kod normalize edilir", () => {
    const result = buildPetitionCreate({
      ...emptyPetitionForm,
      type: "unoffered_course",
      course,
      courseCode: " blg   999e ",
      courseName: " Derin Öğrenme ",
      title: "BLG 999E açılsın",
      body: "Gerekçe",
    });

    expect(result).toEqual({
      ok: true,
      value: {
        type: "unoffered_course",
        course_code: "BLG 999E",
        course_name: "Derin Öğrenme",
        title: "BLG 999E açılsın",
        body: "Gerekçe",
      },
    });
  });

  it("katalog türünde ders seçilmemişse hata verir", () => {
    const result = buildPetitionCreate({ ...emptyPetitionForm, title: "t", body: "b" });

    expect(result).toEqual({ ok: false, errors: { course: "Katalogdan bir ders seçin." } });
  });

  it("boş başlık/metin ve geçersiz ders kodunu yakalar", () => {
    const result = buildPetitionCreate({
      ...emptyPetitionForm,
      type: "unoffered_course",
      courseCode: "123",
      title: "   ",
    });

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(Object.keys(result.errors).sort()).toEqual(["body", "courseCode", "courseName", "title"]);
  });

  it("uzunluk sınırlarını uygular", () => {
    const result = buildPetitionCreate({
      ...emptyPetitionForm,
      course,
      title: "a".repeat(201),
      body: "b".repeat(5001),
    });

    expect(result).toEqual({
      ok: false,
      errors: { title: "En fazla 200 karakter.", body: "En fazla 5000 karakter." },
    });
  });
});

describe("buildDraftInput", () => {
  it("katalog dersi ve gerekçeyle taslak isteği kurar", () => {
    expect(buildDraftInput({ ...emptyPetitionForm, course, reason: " Kontenjan doldu " })).toEqual({
      ok: true,
      value: { type: "quota_increase", course_id: 10, reason: "Kontenjan doldu" },
    });
  });

  it("açılmayan derste kod ve ad gönderir; başlık/metin gerekmez", () => {
    expect(
      buildDraftInput({
        ...emptyPetitionForm,
        type: "unoffered_course",
        courseCode: "blg999e",
        courseName: "Derin Öğrenme",
        reason: "Gerekli",
      }),
    ).toEqual({
      ok: true,
      value: {
        type: "unoffered_course",
        course_code: "BLG999E",
        course_name: "Derin Öğrenme",
        reason: "Gerekli",
      },
    });
  });

  it("gerekçe ve ders yoksa hata verir", () => {
    expect(buildDraftInput(emptyPetitionForm)).toEqual({
      ok: false,
      errors: { course: "Katalogdan bir ders seçin.", reason: "Taslak için gerekçe yazın." },
    });
  });

  it("taslak başlık ve metni forma yazılır, diğer alanlar korunur", () => {
    const form = { ...emptyPetitionForm, course, reason: "r", title: "eski" };

    expect(applyDraft(form, { title: "Yeni başlık", body: "Yeni metin" })).toEqual({
      ...form,
      title: "Yeni başlık",
      body: "Yeni metin",
    });
  });
});

describe("apiFeedback", () => {
  it("hata yoksa null döner", () => {
    expect(apiFeedback(null, "quota_increase")).toBeNull();
  });

  it("503'te elle yazmaya yönlendirir", () => {
    const feedback = apiFeedback(new PetitionApiError("x", 503, "LLM_UNAVAILABLE"), "quota_increase");

    expect(feedback?.manualFallback).toBe(true);
    expect(feedback?.message).toContain("elle yazmaya devam");
  });

  it("409 açılmayan derste ders koduna, katalogda ders seçimine bağlanır", () => {
    const error = new PetitionApiError("Bu ders için zaten bir dilekçe açılmış.", 409, "PETITION_DUPLICATE_COURSE");

    expect(apiFeedback(error, "unoffered_course")?.fields).toEqual({
      courseCode: "Bu ders için zaten bir dilekçe açılmış.",
    });
    expect(apiFeedback(error, "new_section")?.fields).toEqual({
      course: "Bu ders için zaten bir dilekçe açılmış.",
    });
  });

  it("COURSE_IN_CATALOG ders kodu alanına bağlanır", () => {
    const error = new PetitionApiError("Bu ders katalogda var.", 422, "COURSE_IN_CATALOG");
    expect(apiFeedback(error, "unoffered_course")).toEqual({
      fields: { courseCode: "Bu ders katalogda var." },
      message: null,
      manualFallback: false,
    });
  });

  it("?type= ile bilinen tür önceden seçilir, bilinmeyen yok sayılır", () => {
    expect(initialPetitionForm("unoffered_course").type).toBe("unoffered_course");
    expect(initialPetitionForm("hack")).toBe(emptyPetitionForm);
    expect(initialPetitionForm(null)).toBe(emptyPetitionForm);
  });

  it("422 alan hatalarını Türkçe alan mesajına, model hatasını genel mesaja çevirir", () => {
    const error = new PetitionApiError("Gönderilen veriler geçersiz.", 422, "VALIDATION_ERROR", {
      fields: [
        { loc: ["body", "course_name"], msg: "String should have at most 200 characters", type: "string_too_long" },
        { loc: ["body", "reason"], msg: "Field required", type: "missing" },
        { loc: ["body"], msg: "Value error, Ders kodu geçersiz (ör. BLG 999E).", type: "value_error" },
      ],
    });

    expect(apiFeedback(error, "unoffered_course")).toEqual({
      fields: { courseName: "Bu alan çok uzun.", reason: "Bu alan gerekli." },
      message: "Ders kodu geçersiz (ör. BLG 999E).",
      manualFallback: false,
    });
  });

  it("ayrıntısız 422'de genel kontrol mesajı verir", () => {
    expect(apiFeedback(new PetitionApiError("x", 422, "VALIDATION_ERROR"), "quota_increase")?.message).toBe(
      "Gönderilen bilgileri kontrol edin.",
    );
  });

  it("diğer hatalarda sunucu mesajını gösterir", () => {
    expect(apiFeedback(new PetitionApiError("Giriş yapmalısınız.", 401, "AUTH_REQUIRED"), "quota_increase")).toEqual({
      fields: {},
      message: "Giriş yapmalısınız.",
      manualFallback: false,
    });
    expect(apiFeedback(new Error("Ağ hatası"), "quota_increase")?.message).toBe("Ağ hatası");
  });
});
