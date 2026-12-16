import { describe, expect, it } from "vitest";

import { errorMessage } from "./errors";

describe("auth error messages", () => {
  it("maps known API codes to Turkish messages", () => {
    expect(errorMessage({ error: { code: "ACCOUNT_SUSPENDED" } }, "fallback")).toContain(
      "askıya alınmış",
    );
    expect(errorMessage({ error: { code: "INVALID_CREDENTIALS" } }, "fallback")).toBe(
      "E-posta veya şifre hatalı.",
    );
    expect(errorMessage({ error: { code: "EMAIL_NOT_VERIFIED" } }, "fallback")).toContain(
      "doğrulanmamış",
    );
    expect(errorMessage({ error: { code: "VERIFICATION_LINK_INVALID" } }, "fallback")).toContain(
      "geçersiz",
    );
  });

  it("uses the server message and then the fallback", () => {
    expect(errorMessage({ error: { code: "UNKNOWN", message: "Sunucu mesajı" } }, "fallback")).toBe(
      "Sunucu mesajı",
    );
    expect(errorMessage(undefined, "fallback")).toBe("fallback");
  });
});
