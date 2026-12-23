import { Box, Button, Card, CardContent, Link, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { PETITION_TYPE_LABELS, type Petition } from "../api";
import { SignatureProgress } from "./SignatureProgress";

interface PetitionCardProps {
  petition: Petition;
  /** Başlık bu sayfaya bağlanır (detay, imza sayısı). */
  detailPath: string;
  busy: boolean;
  onSign: (petitionId: number) => void;
  onWithdraw: (petitionId: number) => void;
}

/** Dilekçe özeti; imzalama ve geri çekme tek tıkla yapılır (FR-14, NFR-07). */
export function PetitionCard({ petition, detailPath, busy, onSign, onWithdraw }: PetitionCardProps) {
  const signed = petition.my_signature;
  return (
    <Card variant="outlined" component="article" aria-labelledby={`petition-${petition.id}`}>
      <CardContent>
        <Stack spacing={1.5}>
          <Typography
            id={`petition-${petition.id}`}
            variant="subtitle1"
            component="h2"
            sx={{ overflowWrap: "anywhere" }}
          >
            <Link
              component={RouterLink}
              to={detailPath}
              underline="hover"
              color="inherit"
              // Dokunma alanı 44px; eksi dış boşluk iç boşluğu dengeler, kartın boyu değişmez.
              sx={{ display: "inline-block", minHeight: 44, pt: "12px", mt: "-12px", pb: "6px", mb: "-6px" }}
            >
              {petition.title}
            </Link>
          </Typography>
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{
              overflowWrap: "anywhere",
              fontSize: 14,
              lineHeight: 1.35,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {petition.course_code} / {PETITION_TYPE_LABELS[petition.type]}
          </Typography>
          <Typography
            variant="body2"
            color="text.secondary"
            sx={{ overflowWrap: "anywhere", fontSize: 13, lineHeight: 1.3 }}
          >
            {petition.course_name} · {petition.creator.full_name}
          </Typography>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              rowGap: 1,
              columnGap: 3, // ilerleme çubuğu düğmeye yapışmasın
              flexWrap: "wrap",
            }}
          >
            <SignatureProgress petition={petition} compact />
            <Button
              variant={signed ? "outlined" : "contained"}
              disabled={busy}
              aria-pressed={signed}
              onClick={() => (signed ? onWithdraw(petition.id) : onSign(petition.id))}
              sx={{ minHeight: 44 }}
            >
              {signed ? "İmzayı geri çek" : "İmzala"}
            </Button>
          </Box>
        </Stack>
      </CardContent>
    </Card>
  );
}
