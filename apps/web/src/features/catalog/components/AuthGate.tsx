import { Alert, Box, Paper, Typography } from "@mui/material";
import { type ReactNode, useSyncExternalStore } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../auth";
import { isEmbedPath } from "../filters";

export function AuthGate({ children }: { children: ReactNode }) {
  const location = useLocation();
  const authenticated = useSyncExternalStore(
    subscribeAuth,
    hasSession,
    () => false,
  );

  if (!authenticated) {
    if (isEmbedPath(location.pathname)) {
      return (
        <Box sx={{ maxWidth: 520, mx: "auto", py: 2 }}>
          <Paper variant="outlined" sx={{ p: 3 }}>
            <Alert severity="info">
              Ders kataloğunu görüntülemek için giriş yapmanız gerekiyor.
            </Alert>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
              Lütfen mobil uygulamada oturum açtıktan sonra bu ekranı yeniden
              açın.
            </Typography>
          </Paper>
        </Box>
      );
    }
    return <Navigate to="/auth/login" replace />;
  }

  return <>{children}</>;
}
