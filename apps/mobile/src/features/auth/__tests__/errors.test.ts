import { NETWORK_ERROR_MESSAGE, errorCode, errorMessage, sessionEndedMessage } from "../errors";

function envelope(code: string, details: Record<string, unknown> = {}, message = "Sunucu mesajı") {
  return { error: { code, message, details } };
}

test("doğrulanmamış ve askıya alınmış hesaplar için Türkçe metin döner", () => {
  expect(errorMessage(envelope("EMAIL_NOT_VERIFIED"), "x")).toBe(
    "Hesabınız doğrulanmamış. E-postanıza gelen doğrulama linkini kullanın veya yeni bir link isteyin.",
  );
  expect(errorMessage(envelope("ACCOUNT_SUSPENDED"), "x")).toBe(
    "Bu hesap askıya alınmış. Destek için üniversite yönetimine başvurun.",
  );
  expect(errorMessage(envelope("INVALID_CREDENTIALS"), "x")).toBe("E-posta veya şifre hatalı.");
});

test("süresi dolmuş link için yeni link gönderilip gönderilmediği ayrılır", () => {
  expect(errorMessage(envelope("VERIFICATION_LINK_EXPIRED", { new_link_sent: true }), "x")).toBe(
    "Doğrulama linkinin süresi dolmuş. Yeni bir doğrulama linki e-posta adresinize gönderildi.",
  );
  expect(errorMessage(envelope("VERIFICATION_LINK_EXPIRED", { new_link_sent: false }), "x")).toBe(
    "Doğrulama linkinin süresi dolmuş. Yeni bir link isteyin.",
  );
});

test("bilinmeyen kodda sunucu mesajı, mesaj yoksa yedek metin döner", () => {
  expect(errorMessage(envelope("TOO_MANY_REQUESTS", {}, "Çok fazla deneme."), "x")).toBe(
    "Çok fazla deneme.",
  );
  expect(errorMessage(undefined, "Yedek")).toBe("Yedek");
  expect(errorCode(envelope("EMAIL_NOT_VERIFIED"))).toBe("EMAIL_NOT_VERIFIED");
  expect(errorCode(undefined)).toBeNull();
});

test("oturum kapanma nedeni: askıya alma web metniyle, diğerleri yeniden giriş ister", () => {
  expect(sessionEndedMessage("ACCOUNT_SUSPENDED")).toBe(
    errorMessage(envelope("ACCOUNT_SUSPENDED"), "x"),
  );
  expect(sessionEndedMessage("SESSION_EXPIRED")).toBe(
    "Oturumunuzun süresi doldu. Lütfen yeniden giriş yapın.",
  );
});

// Kabul kriteri (#9): mesajlar web'dekinin aynısı. Web modülü bağımlılıksızdır; testte yüklenir.
type ErrorsModule = {
  NETWORK_ERROR_MESSAGE: string;
  errorMessage: (error: unknown, fallback: string) => string;
};
const web = jest.requireActual<ErrorsModule>("../../../../../web/src/features/auth/errors");

const CODES = [
  "EMAIL_ALREADY_REGISTERED",
  "EMAIL_NOT_VERIFIED",
  "ACCOUNT_SUSPENDED",
  "INVALID_CREDENTIALS",
  "VERIFICATION_LINK_INVALID",
  "VERIFICATION_LINK_EXPIRED",
  "EMAIL_DOMAIN_NOT_ALLOWED",
  "EMAIL_INVALID",
  "EMAIL_SERVICE_UNAVAILABLE",
  "VALIDATION_ERROR",
  "TOO_MANY_REQUESTS",
];

test.each(CODES)("%s için metin web'dekiyle birebir aynı", (code) => {
  for (const details of [{}, { new_link_sent: true }, { new_link_sent: false }]) {
    const error = envelope(code, details);
    expect(errorMessage(error, "Yedek")).toBe(web.errorMessage(error, "Yedek"));
  }
});

test("bağlantı hatası metni web'dekiyle aynı", () => {
  expect(NETWORK_ERROR_MESSAGE).toBe(web.NETWORK_ERROR_MESSAGE);
});
