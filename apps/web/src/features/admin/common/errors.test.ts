import { describe, expect, it } from "vitest";

import { AdminApiError, NETWORK_ERROR, errorMessage, isForbidden, toAdminApiError } from "./errors";

describe("toAdminApiError", () => {
  it("reads code and message from the error body", () => {
    const error = toAdminApiError({ error: { code: "X", message: "Sunucu metni" } }, 409);
    expect(error).toMatchObject({ status: 409, code: "X", serverMessage: "Sunucu metni" });
  });

  it("tolerates a missing body", () => {
    expect(toAdminApiError(undefined, 500)).toMatchObject({ status: 500, code: null, serverMessage: null });
  });
});

describe("errorMessage", () => {
  const err = (status: number | null, code: string | null, message: string | null = null) =>
    new AdminApiError(status, code, message);

  it("prefers the Turkish text of a known code over the server text", () => {
    expect(errorMessage(err(409, "CLUB_NAME_TAKEN", "other"))).toBe("Bu adla bir kulüp zaten var.");
  });

  it("explains an expired session (401) and missing rights (403)", () => {
    expect(errorMessage(err(401, "UNAUTHORIZED", "x"))).toBe("Oturumunuzun süresi doldu. Lütfen tekrar giriş yapın.");
    expect(errorMessage(err(403, "FORBIDDEN", "x"))).toBe("Bu sayfa yalnızca yöneticiler içindir.");
  });

  it.each([404, 409, 422])("shows the server text for an unknown code (%s)", (status) => {
    expect(errorMessage(err(status, "SOMETHING", "Sunucunun Türkçe mesajı."))).toBe("Sunucunun Türkçe mesajı.");
  });

  it("falls back to a generic text", () => {
    expect(errorMessage(err(500, null, null))).toBe("İşlem tamamlanamadı. Lütfen tekrar deneyin.");
    expect(errorMessage(err(422, null, "   "))).toBe("İşlem tamamlanamadı. Lütfen tekrar deneyin.");
    expect(errorMessage(new Error("boom"))).toBe("İşlem tamamlanamadı. Lütfen tekrar deneyin.");
  });

  it("explains a network failure", () => {
    expect(errorMessage(err(null, NETWORK_ERROR))).toBe(
      "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
    );
  });
});

describe("isForbidden", () => {
  it("is true only for 403", () => {
    expect(isForbidden(new AdminApiError(403, "FORBIDDEN"))).toBe(true);
    expect(isForbidden(new AdminApiError(401, "UNAUTHORIZED"))).toBe(false);
    expect(isForbidden(new Error("x"))).toBe(false);
  });
});
