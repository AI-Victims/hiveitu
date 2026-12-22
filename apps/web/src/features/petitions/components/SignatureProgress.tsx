import { Box, LinearProgress, Typography } from "@mui/material";

import type { Petition } from "../api";

/**
 * İmza sayısı; topluluğu henüz açılmamış açılmayan ders dilekçesinde "12 / 20 imza" ve çubuk
 * (FR-14, FR-17). Eşik sonradan değişebildiği için topluluk açıldıktan sonra gösterilmez.
 * Eşik tanımlı değilse ve katalog dilekçelerinde `signature_threshold` boştur.
 */
export function SignatureProgress({ petition }: { petition: Petition }) {
  const count = petition.signature_count;
  const threshold = petition.community_id === null ? petition.signature_threshold : null;

  return (
    // Dar ekranda metin bölünmez, düğme alt satıra iner.
    <Box sx={{ flex: "1 1 auto" }}>
      <Typography aria-live="polite">
        <strong>{count}</strong>
        {threshold !== null && ` / ${threshold}`} imza
        {petition.my_signature && " · Siz imzaladınız"}
      </Typography>
      {threshold !== null && (
        <LinearProgress
          variant="determinate"
          value={Math.min(100, (count / threshold) * 100)}
          aria-label="İmza ilerlemesi"
          aria-valuetext={`${threshold} imzanın ${count} tanesi toplandı`}
          sx={{ mt: 1 }}
        />
      )}
    </Box>
  );
}
