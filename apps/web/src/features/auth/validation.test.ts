import { describe, expect, it } from "vitest";

import { isItuEmail, normalizeEmail, validateLogin, validateRegistration } from "./validation";

describe("auth validation", () => {
  it("accepts only ITU addresses and normalizes case", () => {
    expect(normalizeEmail("  Ayse.Yilmaz@ITU.EDU.TR ")).toBe("ayse.yilmaz@itu.edu.tr");
    expect(isItuEmail("ayse.yilmaz@itu.edu.tr")).toBe(true);
    expect(isItuEmail("ayse.yilmaz@gmail.com")).toBe(false);
    expect(isItuEmail("ayse@itu.edu.tr.example.com")).toBe(false);
  });

  it("reports registration field errors", () => {
    expect(
      validateRegistration({ fullName: "", email: "not-an-email", password: "short" }),
    ).toEqual({
      fullName: "Ad ve soyadınızı girin.",
      email: "Geçerli bir e-posta adresi girin.",
      password: "Şifre en az 8 karakter olmalıdır.",
    });
  });

  it("rejects non-ITU registration but accepts a valid one", () => {
    expect(
      validateRegistration({
        fullName: "Ayşe Yılmaz",
        email: "ayse@gmail.com",
        password: "correct-horse",
      }).email,
    ).toBe("Yalnızca @itu.edu.tr adresleriyle kayıt olabilirsiniz.");
    expect(
      validateRegistration({
        fullName: "Ayşe Yılmaz",
        email: "ayse@itu.edu.tr",
        password: "correct-horse",
      }),
    ).toEqual({});
  });

  it("requires login fields", () => {
    expect(validateLogin("", "")).toEqual({
      email: "Geçerli bir e-posta adresi girin.",
      password: "Şifrenizi girin.",
    });
  });
});
