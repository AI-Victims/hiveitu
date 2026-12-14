import { Box, Paper, Stack, Typography } from "@mui/material";

/**
 * #5 iskeleti için geçici giriş sayfası. Gerçek form #8'de gelecek.
 */
export function LoginPage() {
  return (
    <Box sx={{ display: "flex", justifyContent: "center", py: { xs: 2, md: 6 } }}>
      <Paper sx={{ p: { xs: 2, md: 4 }, width: "100%", maxWidth: 480 }}>
        <Stack spacing={2}>
          <Typography variant="h5" component="h1">
            HiveITU'ya giriş
          </Typography>
          <Typography color="text.secondary">
            Giriş, kayıt ve e-posta doğrulama ekranları #8'de eklenecek.
          </Typography>
        </Stack>
      </Paper>
    </Box>
  );
}
