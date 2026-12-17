import { describe, expect, it } from "vitest";

import {
  ListingApiError,
  NETWORK_ERROR_MESSAGE,
  errorMessage,
  extractErrorCode,
  toListingApiError,
  toNetworkApiError,
} from "./errors";

describe("listings errors", () => {
  it("maps known listing and moderation error codes to Turkish messages", () => {
    const cases: Array<[string, string]> = [
      ["LISTING_NOT_FOUND", "İlan bulunamadı."],
      ["NOT_LISTING_OWNER", "Bu işlemi yalnızca ilanı açan kişi yapabilir."],
      ["LISTING_IN_PAST", "İlanın zamanı gelecekte olmalıdır."],
      ["LISTING_STARTED", "İlanın başlangıç zamanı geçti."],
      ["LISTING_CANCELLED", "Bu ilan iptal edildi."],
      ["ITEM_REMOVED", "Bu ilan bir moderatör tarafından kaldırıldı."],
      ["CANNOT_JOIN_OWN_LISTING", "Kendi ilanınıza katılamazsınız."],
      ["LISTING_FULL", "İlanın kapasitesi doldu."],
      ["ALREADY_REPORTED", "Bu ilanı zaten bildirdiniz."],
      ["CANNOT_REPORT_OWN_ITEM", "Kendi ilanınızı bildiremezsiniz."],
      ["ITEM_NOT_FOUND", "Bildirilecek ilan bulunamadı."],
      ["FORBIDDEN", "Bu işlem için yetkiniz yok."],
      ["UNAUTHORIZED", "Bu işlem için giriş yapmalısınız."],
      ["INVALID_CURSOR", "Sayfa bilgisi geçersizleşti. Listeyi yenileyin."],
      ["VALIDATION_ERROR", "Girdiğiniz bilgiler geçerli değil. Alanları kontrol edin."],
    ];

    for (const [code, expected] of cases) {
      expect(errorMessage({ error: { code, message: "raw" } }, "yedek")).toBe(expected);
    }
  });

  it("includes participant_count in CAPACITY_BELOW_PARTICIPANTS message when provided", () => {
    expect(
      errorMessage(
        {
          error: {
            code: "CAPACITY_BELOW_PARTICIPANTS",
            details: { participant_count: 3 },
          },
        },
        "yedek",
      ),
    ).toBe("Kapasite mevcut katılımcı sayısının (3) altına indirilemez.");

    expect(
      errorMessage({ error: { code: "CAPACITY_BELOW_PARTICIPANTS" } }, "yedek"),
    ).toBe("Kapasite mevcut katılımcı sayısının altına indirilemez.");
  });

  it("falls back to server message or fallback for unknown codes", () => {
    expect(errorMessage({ error: { code: "UNKNOWN", message: "Özel mesaj" } }, "yedek")).toBe(
      "Özel mesaj",
    );
    expect(errorMessage({}, "İşlem başarısız.")).toBe("İşlem başarısız.");
  });

  it("builds ListingApiError for API and network failures", () => {
    const apiErr = toListingApiError(
      { error: { code: "LISTING_FULL", message: "full" } },
      "yedek",
      409,
    );
    expect(apiErr).toBeInstanceOf(ListingApiError);
    expect(apiErr.code).toBe("LISTING_FULL");
    expect(apiErr.status).toBe(409);
    expect(apiErr.isNetworkError).toBe(false);
    expect(apiErr.message).toBe("İlanın kapasitesi doldu.");
    expect(extractErrorCode(apiErr)).toBe("LISTING_FULL");

    const netErr = toNetworkApiError();
    expect(netErr.isNetworkError).toBe(true);
    expect(errorMessage(netErr, "yedek")).toBe(NETWORK_ERROR_MESSAGE);
  });
});
