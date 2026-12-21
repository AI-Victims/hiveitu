import { Typography } from "@mui/material";

import { type DailyQuota, useAiQuota } from "../api";

// Hak UTC gece yarısı yenilenir; Türkiye yıl boyu UTC+3 olduğu için bu saat 03:00'tür.
const resetTime = new Intl.DateTimeFormat("tr-TR", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Europe/Istanbul",
});

/** Kalan hak metni; sınır yoksa (ayar boş ya da yönetici) `null`. Hak bitmeden %0 yazmaz. */
export function quotaText({ limit, remaining, resets_at }: DailyQuota): string | null {
  if (limit === null || remaining === null) return null;
  const renews = `Saat ${resetTime.format(new Date(resets_at))}'te yenilenir`;
  if (remaining <= 0) return `Bugünkü AI hakkınız doldu · ${renews}`;
  const percent = Math.min(100, Math.max(1, Math.floor((remaining / limit) * 100)));
  return `Bugünkü AI hakkınızdan kalan: %${percent} · ${renews}`;
}

/** Dilekçe taslağında bugünkü kalan AI hakkı (#403). Yüklenirken, hata alınca ve sınır yokken görünmez. */
export function AiQuotaLine() {
  const { data } = useAiQuota();
  const text = data ? quotaText(data) : null;
  if (text === null) return null;
  return (
    <Typography variant="body2" color="text.secondary" sx={{ mt: 1, overflowWrap: "anywhere" }}>
      {text}
    </Typography>
  );
}
