import { Alert, Button, Stack, Typography } from "@mui/material";
import { type ReactNode, useSyncExternalStore } from "react";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../auth";

/** Oturum yoksa çocukları render etmez; böylece hiçbir istek atılmaz. */
export function AuthGate({ children }: { children: ReactNode }) {
  const signedIn = useSyncExternalStore(subscribeAuth, hasSession, () => false);
  const embed = useLocation().pathname.startsWith("/embed/");
  if (signedIn) return <>{children}</>;

  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2 }}>
      <Alert severity="info">Slayt asistanını kullanmak için giriş yapmanız gerekiyor.</Alert>
      {embed ? (
        <Typography variant="body2" color="text.secondary">
          Lütfen uygulamada oturum açtıktan sonra bu ekranı yeniden açın.
        </Typography>
      ) : (
        <Button component={RouterLink} to="/auth/login" variant="contained" sx={{ alignSelf: "flex-start" }}>
          Giriş yap
        </Button>
      )}
    </Stack>
  );
}
