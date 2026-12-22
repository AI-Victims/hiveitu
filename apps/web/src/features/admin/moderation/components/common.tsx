import { Alert, Button, Stack, Typography } from "@mui/material";
import { type ReactNode, useSyncExternalStore } from "react";
import { Link as RouterLink } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../../auth";
import type { ItemType, QueueItem } from "../api";

/** Uzun kelimeler 360 px'te yatay kaydırma yaratmasın. */
export const wrapText = { overflowWrap: "anywhere", wordBreak: "break-word", whiteSpace: "pre-wrap" } as const;

export const TYPE_LABELS: Record<ItemType, string> = {
  thread: "Başlık",
  comment: "Yorum",
  answer: "Asistan cevabı",
  listing: "İlan",
};

const CATEGORY_LABELS: Record<string, string> = {
  harassment: "Taciz",
  hate: "Nefret söylemi",
  sexual: "Cinsel içerik",
  spam: "Spam",
  other: "Diğer",
  none: "Sorun yok",
};

export function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category;
}

export function formatDate(value: string): string {
  return new Date(value).toLocaleString("tr-TR", { dateStyle: "medium", timeStyle: "short" });
}

/** İçeriğin sahibi. E-postayı sunucu yalnızca yöneticiye gönderir. */
export function AuthorLine({ author }: { author: QueueItem["author"] }) {
  if (!author) return null;
  return (
    <Typography variant="body2" color="text.secondary" sx={wrapText}>
      {`Yazan: ${author.full_name}${author.email ? ` · ${author.email}` : ""}`}
    </Typography>
  );
}

/** Oturum yoksa çocukları render etmez; böylece hiçbir istek atılmaz. */
export function AuthGate({ children }: { children: ReactNode }) {
  const signedIn = useSyncExternalStore(subscribeAuth, hasSession, () => false);
  if (signedIn) return <>{children}</>;
  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2 }}>
      <Alert severity="info">Moderasyon ekranını kullanmak için giriş yapmanız gerekiyor.</Alert>
      <Button component={RouterLink} to="/auth/login" variant="contained" sx={{ alignSelf: "flex-start" }}>
        Giriş yap
      </Button>
    </Stack>
  );
}
