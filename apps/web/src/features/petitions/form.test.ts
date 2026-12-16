import { describe, expect, it } from "vitest";

import { buildPetitionCreate, emptyPetitionForm } from "./form";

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
