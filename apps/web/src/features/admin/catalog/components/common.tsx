import { Alert, Button, Stack } from "@mui/material";
import { type ReactNode, useSyncExternalStore } from "react";
import { Link as RouterLink } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../../auth";

/**
 * PR 1-2'deki `AuthGate`'in küçük kopyası; admin ekranları birleşince tek yardımcıya indirilecek (#35).
 */

/** Uzun kelimeler 360 px'te yatay kaydırma yaratmasın. */
export const wrapText = { overflowWrap: "anywhere", wordBreak: "break-word" } as const;

/** Oturum yoksa çocukları render etmez; böylece hiçbir istek atılmaz. */
export function AuthGate({ children }: { children: ReactNode }) {
  const signedIn = useSyncExternalStore(subscribeAuth, hasSession, () => false);
  if (signedIn) return <>{children}</>;
  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2 }}>
      <Alert severity="info">Ders kataloğu yönetimini kullanmak için giriş yapmanız gerekiyor.</Alert>
      <Button component={RouterLink} to="/auth/login" variant="contained" sx={{ alignSelf: "flex-start" }}>
        Giriş yap
      </Button>
    </Stack>
  );
}
