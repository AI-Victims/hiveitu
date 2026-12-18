import { isItuEmail, normalizeEmail, validateLogin, validateRegistration } from "../validation";

const VALID = { fullName: "Ayşe Yılmaz", email: "ayse@itu.edu.tr", password: "gizli-sifre" };

test("e-posta kırpılır ve küçük harfe çevrilir", () => {
  expect(normalizeEmail("  Ayse.Yilmaz@ITU.edu.tr ")).toBe("ayse.yilmaz@itu.edu.tr");
  expect(isItuEmail("Ayse@ITU.EDU.TR")).toBe(true);
  expect(isItuEmail("ayse@gmail.com")).toBe(false);
  expect(isItuEmail("ayse@student.itu.edu.tr")).toBe(false);
});

test("geçerli kayıt alanlarında hata yok", () => {
  expect(validateRegistration(VALID)).toEqual({});
});

test("kayıtta ITU dışı adres, kısa şifre ve boş ad reddedilir", () => {
  expect(validateRegistration({ fullName: "  ", email: "ayse@gmail.com", password: "1234567" })).toEqual({
    fullName: "Ad ve soyadınızı girin.",
    email: "Yalnızca @itu.edu.tr adresleriyle kayıt olabilirsiniz.",
    password: "Şifre en az 8 karakter olmalıdır.",
  });
});

test("kayıtta uzunluk üst sınırları uygulanır", () => {
  expect(
    validateRegistration({ ...VALID, fullName: "a".repeat(121), password: "a".repeat(129) }),
  ).toEqual({
    fullName: "Ad ve soyad en fazla 120 karakter olabilir.",
    password: "Şifre en fazla 128 karakter olabilir.",
  });
  expect(validateRegistration({ ...VALID, email: "geçersiz" }).email).toBe(
    "Geçerli bir e-posta adresi girin.",
  );
});

test("girişte e-posta biçimi ve boş şifre kontrol edilir", () => {
  expect(validateLogin("ayse@itu.edu.tr", "x")).toEqual({});
  expect(validateLogin("ayse", "")).toEqual({
    email: "Geçerli bir e-posta adresi girin.",
    password: "Şifrenizi girin.",
  });
});
