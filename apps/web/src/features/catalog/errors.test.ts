import { describe, expect, it } from "vitest";

import {
  CatalogApiError,
  NETWORK_ERROR_MESSAGE,
  errorMessage,
  extractErrorCode,
  isCatalogUnavailable,
  isCourseNotFound,
  isForbiddenError,
} from "./errors";

describe("catalog error helpers", () => {
  it("maps known ADR-0008 error codes to Turkish messages", () => {
    expect(
      errorMessage(
        { error: { code: "COURSE_LIST_NOT_AVAILABLE" } },
        "fallback",
      ),
    ).toBe("Bu dönemin ders listesi henüz yüklenmedi.");
    expect(
      errorMessage({ error: { code: "COURSE_NOT_FOUND" } }, "fallback"),
    ).toBe("Ders bulunamadı.");
    expect(errorMessage({ error: { code: "FORBIDDEN" } }, "fallback")).toBe(
      "Bu işlem yalnızca öğrenci hesapları için kullanılabilir.",
    );
    expect(
      errorMessage({ error: { code: "VALIDATION_ERROR" } }, "fallback"),
    ).toContain("Gönderilen bilgiler geçerli değil");
    expect(
      errorMessage({ error: { code: "INVALID_CURSOR" } }, "fallback"),
    ).toContain("sayfa bilgisi geçersiz");
  });

  it("preserves the backend CRN message for SECTION_INVALID", () => {
    expect(
      errorMessage(
        {
          error: {
            code: "SECTION_INVALID",
            message: "99999 CRN'li şube bu dersin aktif şubeleri arasında yok.",
          },
        },
        "fallback",
      ),
    ).toBe("99999 CRN'li şube bu dersin aktif şubeleri arasında yok.");

    expect(
      errorMessage({ error: { code: "SECTION_INVALID" } }, "fallback"),
    ).toBe("Seçilen şube bu dersin aktif şubeleri arasında yok.");
  });

  it("handles CatalogApiError, TypeError network errors, server message, and fallback", () => {
    const apiErr = new CatalogApiError(
      404,
      "COURSE_NOT_FOUND",
      "Ders bulunamadı.",
    );
    expect(errorMessage(apiErr, "fallback")).toBe("Ders bulunamadı.");
    expect(errorMessage(new TypeError("Failed to fetch"), "fallback")).toBe(
      NETWORK_ERROR_MESSAGE,
    );
    expect(
      errorMessage(
        { error: { code: "UNKNOWN", message: "Özel mesaj" } },
        "fallback",
      ),
    ).toBe("Özel mesaj");
    expect(errorMessage(undefined, "fallback")).toBe("fallback");
  });

  it("extracts error code and evaluates predicates", () => {
    expect(extractErrorCode({ error: { code: "FORBIDDEN" } })).toBe(
      "FORBIDDEN",
    );
    expect(extractErrorCode(null)).toBeNull();

    expect(
      isCatalogUnavailable(
        new CatalogApiError(404, "COURSE_LIST_NOT_AVAILABLE", "Yok"),
      ),
    ).toBe(true);
    expect(
      isCatalogUnavailable(new CatalogApiError(404, "COURSE_NOT_FOUND", "Yok")),
    ).toBe(false);

    expect(
      isCourseNotFound(new CatalogApiError(404, "COURSE_NOT_FOUND", "Yok")),
    ).toBe(true);
    expect(isForbiddenError(new CatalogApiError(403, null, "Yasak"))).toBe(
      true,
    );
    expect(
      isForbiddenError(new CatalogApiError(403, "FORBIDDEN", "Yasak")),
    ).toBe(true);
    expect(
      isForbiddenError(new CatalogApiError(401, "UNAUTHORIZED", "Yetkisiz")),
    ).toBe(false);
  });
});
