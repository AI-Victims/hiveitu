import { Box, Button, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

export function NotFound() {
  return (
    <Box sx={{ py: 8, textAlign: "center" }}>
      <Typography variant="h4" gutterBottom>
        Sayfa bulunamadı
      </Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        Aradığın sayfa taşınmış veya hiç var olmamış olabilir.
      </Typography>
      <Button component={RouterLink} to="/auth/login" variant="contained">
        Girişe dön
      </Button>
    </Box>
  );
}
