import { Box, Button, Card, CardContent, Chip, Stack, Typography } from "@mui/material";

import { PETITION_TYPE_LABELS, type Petition } from "../api";

interface PetitionCardProps {
  petition: Petition;
  busy: boolean;
  onSign: (petitionId: number) => void;
  onWithdraw: (petitionId: number) => void;
}

/** Dilekçe özeti; imzalama ve geri çekme tek tıkla yapılır (FR-14, NFR-07). */
export function PetitionCard({ petition, busy, onSign, onWithdraw }: PetitionCardProps) {
  const signed = petition.my_signature;
  return (
    <Card variant="outlined" component="article" aria-labelledby={`petition-${petition.id}`}>
      <CardContent>
        <Stack spacing={1}>
          <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap", rowGap: 1 }}>
            <Chip size="small" label={PETITION_TYPE_LABELS[petition.type]} />
            <Chip size="small" variant="outlined" label={petition.course_code} />
          </Stack>
          <Typography
            id={`petition-${petition.id}`}
            variant="subtitle1"
            component="h2"
            sx={{ overflowWrap: "anywhere" }}
          >
            {petition.title}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
            {petition.course_name} · {petition.creator.full_name}
          </Typography>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 1,
              flexWrap: "wrap",
            }}
          >
            <Typography variant="body2" aria-label={`${petition.signature_count} imza`}>
              <strong>{petition.signature_count}</strong> imza
            </Typography>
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
