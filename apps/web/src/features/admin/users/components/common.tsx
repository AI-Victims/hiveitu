import { Alert, Button, Stack } from "@mui/material";
import { type ReactNode, useSyncExternalStore } from "react";
import { Link as RouterLink } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../../auth";
import type { Role } from "../api";

/**
 * PR 1'in (moderasyon) `AuthGate`'inin küçük kopyası; admin ekranları birleşince tek yardımcıya
 * indirilecek (#35).
 */

/** Uzun kelimeler 360 px'te yatay kaydırma yaratmasın. */
export const wrapText = { overflowWrap: "anywhere", wordBreak: "break-word" } as const;

/** Rollerin gösterim ve gönderim sırası. */
export const ROLE_ORDER: Role[] = ["student", "community_moderator", "club_representative", "admin"];

export const ROLE_LABELS: Record<Role, string> = {
  student: "Öğrenci",
  community_moderator: "Topluluk moderatörü",
  club_representative: "Kulüp temsilcisi",
  admin: "Yönetici",
};

export function isRole(value: string): value is Role {
  return (ROLE_ORDER as string[]).includes(value);
}

/** Oturum yoksa çocukları render etmez; böylece hiçbir istek atılmaz. */
export function AuthGate({ children }: { children: ReactNode }) {
  const signedIn = useSyncExternalStore(subscribeAuth, hasSession, () => false);
  if (signedIn) return <>{children}</>;
  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2 }}>
      <Alert severity="info">Kullanıcı yönetimini kullanmak için giriş yapmanız gerekiyor.</Alert>
      <Button component={RouterLink} to="/auth/login" variant="contained" sx={{ alignSelf: "flex-start" }}>
        Giriş yap
      </Button>
    </Stack>
  );
}
