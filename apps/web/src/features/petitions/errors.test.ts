import { describe, expect, it } from "vitest";

import {
  NETWORK_ERROR_MESSAGE,
  PetitionApiError,
  errorStatus,
  getErrorMessage,
  getPdfErrorMessage,
  isNotFound,
  isUnauthorized,
  toApiError,
} from "./errors";

function res(status: number): Response {
  return new Response(null, { status });
}

function body(code: string, message = "sunucu mesajı") {
  return { error: { code, message } };
}

describe("petitions errors", () => {
  it.each([
    ["PETITION_DUPLICATE_COURSE", 409, "Bu ders için zaten bir dilekçe açılmış"],
    ["COURSE_IN_CATALOG", 422, "Bu ders katalogda var"],
    ["PETITION_NOT_FOUND", 404, "Dilekçe bulunamadı."],
    ["PETITION_ALREADY_SIGNED", 409, "zaten imzaladınız"],
    ["UNAUTHORIZED", 401, "giriş yapmalısınız"],
    ["FORBIDDEN", 403, "yalnızca öğrenci"],
    ["AI_USER_LIMIT_REACHED", 429, "Bugünkü AI kullanım hakkınız doldu. Hakkınız her gün saat 03:00'te (Türkiye saati) yenilenir."],
  ])("%s kodunu Türkçe mesaja çevirir", (code, status, text) => {
    const err = toApiError(body(code), res(status));
    expect(err).toBeInstanceOf(PetitionApiError);
    expect(err).toMatchObject({ status, code });
    expect(err.message).toContain(text);
  });

  it("tanınmayan kodda sunucu mesajını, mesaj yoksa duruma göre mesajı kullanır", () => {
    expect(toApiError(body("SOMETHING_NEW", "Özel mesaj"), res(400)).message).toBe("Özel mesaj");
    expect(toApiError(undefined, res(503)).message).toContain("kullanılamıyor");
    expect(toApiError(undefined, res(404)).message).toContain("bulunamadı");
    expect(toApiError(undefined, res(500)).message).toContain("tamamlanamadı");
  });

  it("detayları korur ve zaten çevrilmiş hatayı olduğu gibi döner", () => {
    const err = toApiError(
      { error: { code: "VALIDATION_ERROR", message: "x", details: { fields: [] } } },
      res(422),
    );
    expect(err.details).toEqual({ fields: [] });
    expect(toApiError(err)).toBe(err);
  });

  it("durum yardımcıları", () => {
    expect(isUnauthorized(toApiError(undefined, res(401)))).toBe(true);
    expect(isUnauthorized(toApiError(undefined, res(403)))).toBe(false);
    expect(isNotFound(toApiError(undefined, res(404)))).toBe(true);
    expect(errorStatus(toApiError(undefined, res(503)))).toBe(503);
    expect(errorStatus(new Error("x"))).toBeNull();
  });

  it("ağ hatasında bağlantı mesajı gösterir", () => {
    expect(getErrorMessage(new TypeError("Failed to fetch"))).toBe(NETWORK_ERROR_MESSAGE);
    expect(getErrorMessage(null, "yedek")).toBe("yedek");
  });
});

describe("getPdfErrorMessage", () => {
  const msgs = [403, 404, 409, 422].map((status) =>
    getPdfErrorMessage(new PetitionApiError("x", status, null)),
  );

  it("403, 404, 409/422 ve ağ hatası için ayrı Türkçe mesaj verir", () => {
    const network = getPdfErrorMessage(new TypeError("Failed to fetch"));

    expect(msgs[0]).toContain("yalnızca dilekçeyi açan kişi");
    expect(msgs[1]).toContain("bulunamadı");
    expect(msgs[2]).toBe(msgs[3]);
    expect(msgs[2]).toContain("oluşturulamadı");
    expect(network).toBe(NETWORK_ERROR_MESSAGE);
    expect(new Set([msgs[0], msgs[1], msgs[2], network]).size).toBe(4);
  });
});
