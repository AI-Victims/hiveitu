import { Box } from "@mui/material";
import { Outlet } from "react-router-dom";

/**
 * Mobil WebView içinde açılan ders ekranları için kabuksuz düzen.
 * Üst bar, yan menü ve masaüstü boşlukları yoktur; 360px'te yatay kaydırma olmamalıdır.
 */
export function EmbedLayout() {
  return (
    <Box
      sx={{
        minHeight: "100dvh",
        bgcolor: "background.default",
        px: 2,
        py: 2,
        overflowX: "hidden",
      }}
    >
      <Outlet />
    </Box>
  );
}
