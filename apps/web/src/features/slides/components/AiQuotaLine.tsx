import type { components } from "@hiveitu/shared";
import { Typography } from "@mui/material";
import { type QueryClient, useQuery } from "@tanstack/react-query";

import { api } from "../../../app/api";

type DailyQuota = components["schemas"]["DailyQuotaOut"];

/** Dilekçe taslağıyla aynı anahtar: iki ekran aynı önbelleği paylaşır (#403). */
const aiQuotaKey = ["ai-usage", "me"] as const;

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

/** Cevaptan sonra ve hata (429 dahil) gelince çağrılır. */
export function refreshAiQuota(queryClient: QueryClient) {
  return queryClient.invalidateQueries({ queryKey: aiQuotaKey });
}

/** Slayt asistanında bugünkü kalan AI hakkı. Yüklenirken, hata alınca ve sınır yokken görünmez. */
export function AiQuotaLine() {
  const { data } = useQuery({
    queryKey: aiQuotaKey,
    queryFn: async () => {
      const { data: quota } = await api.GET("/api/v1/ai-usage/me");
      if (quota === undefined) throw new Error("AI hakkı alınamadı");
      return quota;
    },
    retry: false,
  });
  const text = data ? quotaText(data) : null;
  if (text === null) return null;
  return (
    <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
      {text}
    </Typography>
  );
}
