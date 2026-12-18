import { Alert, Box, Button, Paper, Stack, Typography } from "@mui/material";
import { type ReactNode, useSyncExternalStore } from "react";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../auth";

export function AuthGate({ children }: { children: ReactNode }) {
  const authenticated = useSyncExternalStore(subscribeAuth, hasSession, () => false);
  const embed = useLocation().pathname.startsWith("/embed/");

  if (authenticated) return <>{children}</>;

  return (
    <Box sx={{ display: "flex", justifyContent: "center", py: { xs: 2, md: 4 } }}>
      <Paper variant="outlined" sx={{ p: 3, width: "100%", maxWidth: 560 }}>
        <Stack spacing={2} alignItems="flex-start">
          <Typography variant="h5" component="h1">
            Oturum gerekli
          </Typography>
          <Alert severity="info">
            Ders topluluklarını görmek ve tartışmalara katılmak için @itu.edu.tr hesabınızla giriş
            yapmalısınız.
          </Alert>
          {embed ? (
            <Typography variant="body2" color="text.secondary">
              Lütfen mobil uygulamada oturum açtıktan sonra bu ekranı yeniden açın.
            </Typography>
          ) : (
            <Button component={RouterLink} to="/auth/login" variant="contained">
              Giriş yap
            </Button>
          )}
        </Stack>
      </Paper>
    </Box>
  );
}
