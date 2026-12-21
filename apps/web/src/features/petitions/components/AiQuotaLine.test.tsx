import { describe, expect, it } from "vitest";

import { quotaText } from "./AiQuotaLine";

const RESETS_AT = "2026-12-16T00:00:00Z"; // Türkiye saatiyle 03:00

const quota = (limit: number | null, remaining: number | null) => ({
  limit,
  used: limit !== null && remaining !== null ? limit - remaining : 0,
  remaining,
  resets_at: RESETS_AT,
});

describe("quotaText", () => {
  it("kalan yüzdeyi ve Türkiye saatiyle yenilenme saatini gösterir", () => {
    expect(quotaText(quota(1000, 350))).toBe("Bugünkü AI hakkınızdan kalan: %35 · Saat 03:00'te yenilenir");
  });

  it("yüzdeyi aşağı yuvarlar", () => {
    expect(quotaText(quota(1000, 999))).toBe("Bugünkü AI hakkınızdan kalan: %99 · Saat 03:00'te yenilenir");
  });

  it("hak bitmeden %0 göstermez", () => {
    expect(quotaText(quota(1000, 1))).toBe("Bugünkü AI hakkınızdan kalan: %1 · Saat 03:00'te yenilenir");
  });

  it("hak dolunca doldu der", () => {
    expect(quotaText(quota(1000, 0))).toBe("Bugünkü AI hakkınız doldu · Saat 03:00'te yenilenir");
  });

  it("hiç kullanılmadıysa %100", () => {
    expect(quotaText(quota(1000, 1000))).toBe("Bugünkü AI hakkınızdan kalan: %100 · Saat 03:00'te yenilenir");
  });

  it("sınır yoksa (ya da yöneticiyse) hiçbir şey göstermez", () => {
    expect(quotaText(quota(null, null))).toBeNull();
  });
});
