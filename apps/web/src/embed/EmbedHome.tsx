import { Box, Typography } from "@mui/material";

export function EmbedHome() {
  return (
    <Box>
      <Typography variant="h6" gutterBottom>
        HiveITU gömülü mod
      </Typography>
      <Typography color="text.secondary">
        Ders ekranları bu alanda üst menü olmadan açılır. 360px genişlikte yatay
        kaydırma olmamalıdır.
      </Typography>
    </Box>
  );
}
