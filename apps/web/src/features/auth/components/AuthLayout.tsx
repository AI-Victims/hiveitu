import { Box, Paper, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";

interface AuthLayoutProps {
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function AuthLayout({ title, description, children, footer }: AuthLayoutProps) {
  return (
    <Box sx={{ display: "flex", justifyContent: "center", py: { xs: 2, md: 6 } }}>
      <Paper sx={{ p: { xs: 2, md: 4 }, width: "100%", maxWidth: 520 }}>
        <Stack spacing={2.5}>
          <Box>
            <Typography variant="h5" component="h1" gutterBottom>
              {title}
            </Typography>
            {description ? (
              <Typography color="text.secondary" variant="body2">
                {description}
              </Typography>
            ) : null}
          </Box>
          {children}
          {footer ? <Box>{footer}</Box> : null}
        </Stack>
      </Paper>
    </Box>
  );
}
