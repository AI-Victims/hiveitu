import { Alert, Button, CircularProgress, Stack } from "@mui/material";
import { type ReactNode, useSyncExternalStore } from "react";
import { Link as RouterLink } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../auth";
import { isAdmin, useMe } from "./api";
import { FORBIDDEN_MESSAGE, errorMessage } from "./errors";

/** Uzun kelimeler 360 px'te yatay kaydırma yaratmasın. */
export const wrapText = { overflowWrap: "anywhere", wordBreak: "break-word" } as const;

/** Sayfa kabı: 360 px'te taşmasın diye `minWidth: 0`. */
export const pageSx = { maxWidth: "md", mx: "auto", py: 2, minWidth: 0, width: "100%" } as const;

/**
 * Oturum yoksa giriş ister ve çocukları hiç render etmez (istek atılmaz). Users/catalog/moderation
 * klasörlerindeki `AuthGate` kopyalarının yeni ekranlar için ortak hâli (#343).
 */
export function AuthGate({ children }: { children: ReactNode }) {
  const signedIn = useSyncExternalStore(subscribeAuth, hasSession, () => false);
  if (signedIn) return <>{children}</>;
  return (
    <Stack spacing={2} sx={pageSx}>
      <Alert severity="info">Yönetim ekranlarını kullanmak için giriş yapmanız gerekiyor.</Alert>
      <Button component={RouterLink} to="/auth/login" variant="contained" sx={{ alignSelf: "flex-start" }}>
        Giriş yap
      </Button>
    </Stack>
  );
}

/** Sunucu 403 döndüğünde de gösterilen yetki mesajı. */
export function ForbiddenNotice() {
  return (
    <Stack sx={pageSx}>
      <Alert severity="warning">{FORBIDDEN_MESSAGE}</Alert>
    </Stack>
  );
}

/**
 * `users/me` yönetici değilse yetki mesajı gösterir. Çocuklar yalnızca yöneticiye render edilir,
 * böylece yönetici uçlarına istek gitmez. Sunucu 403'ünü çocuk `ForbiddenNotice` ile gösterir.
 */
export function AdminOnly({ children }: { children: ReactNode }) {
  const me = useMe();
  if (me.isPending) {
    return (
      <Stack sx={pageSx}>
        <CircularProgress aria-label="Yükleniyor" />
      </Stack>
    );
  }
  if (me.isError) {
    return (
      <Stack sx={pageSx}>
        <Alert severity="error">{errorMessage(me.error)}</Alert>
      </Stack>
    );
  }
  if (!isAdmin(me.data)) return <ForbiddenNotice />;
  return <>{children}</>;
}
