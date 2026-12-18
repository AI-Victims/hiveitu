import { describe, expect, it } from "vitest";

import {
  EventApiError,
  NETWORK_ERROR_MESSAGE,
  errorMessage,
  extractErrorCode,
  toEventApiError,
  toNetworkApiError,
} from "./errors";

describe("events errors", () => {
  it("maps event error codes to Turkish messages", () => {
    const cases: Array<[string, string]> = [
      ["NOT_CLUB_REPRESENTATIVE", "Bu kulüp adına etkinlik yönetme yetkiniz yok."],
      ["LOCATION_NOT_FOUND", "Seçilen kampüs lokasyonu bulunamadı."],
      ["EVENT_ENDS_BEFORE_START", "Bitiş, başlangıçtan sonra olmalı."],
      ["CLUB_NOT_FOUND", "Kulüp bulunamadı."],
      ["EVENT_NOT_FOUND", "Etkinlik bulunamadı."],
      ["EVENT_CANCELLED", "Bu etkinlik iptal edildi; değişiklik yapılamaz."],
      ["INVALID_RANGE", "Tarih aralığı geçersiz."],
      ["VALIDATION_ERROR", "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin."],
      ["FORBIDDEN", "Bu işlem için yetkiniz yok."],
      ["UNAUTHORIZED", "Bu işlem için giriş yapmalısınız."],
    ];

    for (const [code, expected] of cases) {
      expect(errorMessage({ error: { code, message: "raw" } }, "yedek")).toBe(expected);
    }
  });

  it("falls back to the server message, then to the given fallback", () => {
    expect(errorMessage({ error: { code: "UNKNOWN", message: "Özel mesaj" } }, "yedek")).toBe(
      "Özel mesaj",
    );
    expect(errorMessage({}, "İşlem başarısız.")).toBe("İşlem başarısız.");
    expect(errorMessage(undefined, "İşlem başarısız.")).toBe("İşlem başarısız.");
  });

  it("wraps API and network errors", () => {
    const apiError = toEventApiError(
      { error: { code: "EVENT_NOT_FOUND", message: "Not found" } },
      "yedek",
      404,
    );
    expect(apiError).toBeInstanceOf(EventApiError);
    expect(apiError.code).toBe("EVENT_NOT_FOUND");
    expect(apiError.status).toBe(404);
    expect(apiError.message).toBe("Etkinlik bulunamadı.");
    expect(extractErrorCode(apiError)).toBe("EVENT_NOT_FOUND");
    expect(errorMessage(apiError, "yedek")).toBe("Etkinlik bulunamadı.");

    const networkError = toNetworkApiError();
    expect(networkError.isNetworkError).toBe(true);
    expect(errorMessage(networkError, "yedek")).toBe(NETWORK_ERROR_MESSAGE);
  });
});
