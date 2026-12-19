import { Box, Button, Paper, Stack, Typography } from "@mui/material";
import { useSyncExternalStore, type ReactNode } from "react";
import { Link as RouterLink } from "react-router-dom";

import { hasSession, subscribeAuth } from "../../auth";

/** Oturum yoksa giriş çağrısı gösterir (profil feature'ındaki kapının eşi). */
export function SignedInOnly({ children }: { children: ReactNode }) {
  const authenticated = useSyncExternalStore(
    subscribeAuth,
    hasSession,
    () => false,
  );
  if (authenticated) return <>{children}</>;
  return (
    <Box
      sx={{ display: "flex", justifyContent: "center", py: { xs: 2, md: 6 } }}
    >
      <Paper sx={{ p: { xs: 2, md: 4 }, width: "100%", maxWidth: 520 }}>
        <Stack spacing={2} alignItems="flex-start">
          <Typography variant="h5" component="h1">
            Oturum gerekli
          </Typography>
          <Typography color="text.secondary">
            Rozetlerinizi görmek için @itu.edu.tr hesabınızla giriş
            yapmalısınız.
          </Typography>
          <Button component={RouterLink} to="/auth/login" variant="contained">
            Giriş yap
          </Button>
        </Stack>
      </Paper>
    </Box>
  );
}
