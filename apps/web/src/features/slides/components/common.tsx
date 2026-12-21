import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import { Alert, Box, Button, Chip, CircularProgress, Stack, Typography } from "@mui/material";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { errorMessage } from "../errors";

export function useIsEmbed(): boolean {
  const { pathname } = useLocation();
  return pathname === "/embed" || pathname.startsWith("/embed/");
}

/** `/embed` altında açıldıysa bağlantılar da orada kalır. */
export function useSlidesBase(): string {
  return useIsEmbed() ? "/embed/slides" : "/slides";
}

/** Yalnızca pozitif tam sayı kimlikleri kabul eder; diğerlerinde istek atılmaz. */
export function parseId(value: string | undefined): number | null {
  if (!value || !/^[1-9]\d*$/.test(value)) return null;
  const id = Number(value);
  return Number.isSafeInteger(id) ? id : null;
}

/** Uzun kelime ve başlıklar 360 px'te yatay kaydırma yaratmasın. */
export const wrapText = { overflowWrap: "anywhere", wordBreak: "break-word" } as const;

/**
 * Cevabın altındaki kaynak slayt etiketleri, görünür "Kaynak slaytlar:" yazısıyla. Yazı, `[ai]`
 * cevabında etiketlerin AI bölümünün kaynağı gibi okunmasını önler (PR #360 incelemesi). Dar
 * ekranda (360 px) etiketler alt satıra geçer.
 */
export function SourceSlides({ pages }: { pages: number[] }) {
  if (pages.length === 0) return null;
  return (
    <Stack
      direction="row"
      spacing={1}
      useFlexGap
      sx={{ flexWrap: "wrap", alignItems: "center", mt: 1 }}
      role="group"
      aria-label="Kaynak slaytlar"
    >
      <Typography variant="body2" component="span" color="text.secondary">
        Kaynak slaytlar:
      </Typography>
      {pages.map((page) => (
        <Chip key={page} size="small" color="primary" variant="outlined" label={`Slayt ${page}`} />
      ))}
    </Stack>
  );
}

export function BackLink({ to, label }: { to: string; label: string }) {
  return (
    <Button component={RouterLink} to={to} startIcon={<ArrowBackIcon />} sx={{ alignSelf: "flex-start" }}>
      {label}
    </Button>
  );
}

export function Loading() {
  return (
    <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
      <CircularProgress aria-label="Yükleniyor" />
    </Box>
  );
}

export function RetryAlert({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  return (
    <Alert
      severity="error"
      sx={wrapText}
      action={
        <Button color="inherit" onClick={onRetry}>
          Tekrar dene
        </Button>
      }
    >
      {errorMessage(error)}
    </Alert>
  );
}

export function LoadMore({ loading, onClick }: { loading: boolean; onClick: () => void }) {
  return (
    <Button variant="outlined" onClick={onClick} disabled={loading} sx={{ alignSelf: "center" }}>
      Daha fazla yükle
    </Button>
  );
}
