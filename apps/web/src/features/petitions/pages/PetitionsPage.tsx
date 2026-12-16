import AddIcon from "@mui/icons-material/Add";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import {
  PETITION_TYPE_LABELS,
  type PetitionType,
  usePetitions,
  useSignPetition,
  useWithdrawSignature,
} from "../api";
import { PetitionCard } from "../components/PetitionCard";

const TYPE_FILTERS: { value: PetitionType | null; label: string }[] = [
  { value: null, label: "Tümü" },
  ...(Object.keys(PETITION_TYPE_LABELS) as PetitionType[]).map((value) => ({
    value,
    label: PETITION_TYPE_LABELS[value],
  })),
];

/** Dilekçeler ana sayfası: tür filtresi, imza sayısı, tek tıkla imzala / geri çek. */
export function PetitionsPage() {
  const [type, setType] = useState<PetitionType | null>(null);
  const petitions = usePetitions(type);
  const sign = useSignPetition();
  const withdraw = useWithdrawSignature();

  const busyId = sign.isPending ? sign.variables : withdraw.isPending ? withdraw.variables : null;
  const actionError = sign.error ?? withdraw.error;

  return (
    <Stack spacing={2} sx={{ maxWidth: 720, mx: "auto", width: "100%" }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1,
          flexWrap: "wrap",
        }}
      >
        <Typography variant="h5" component="h1">
          Dilekçeler
        </Typography>
        <Button
          component={RouterLink}
          to="new"
          variant="contained"
          startIcon={<AddIcon />}
          sx={{ minHeight: 44 }}
        >
          Yeni dilekçe
        </Button>
      </Box>

      <Stack
        direction="row"
        spacing={1}
        role="group"
        aria-label="Dilekçe türü"
        sx={{ flexWrap: "wrap", rowGap: 1 }}
      >
        {TYPE_FILTERS.map((filter) => (
          <Chip
            key={filter.label}
            label={filter.label}
            clickable
            color={type === filter.value ? "primary" : "default"}
            variant={type === filter.value ? "filled" : "outlined"}
            aria-pressed={type === filter.value}
            onClick={() => setType(filter.value)}
            sx={{ minHeight: 44 }}
          />
        ))}
      </Stack>

      {actionError && (
        <Alert severity="error" onClose={() => (sign.error ? sign.reset() : withdraw.reset())}>
          {actionError.message}
        </Alert>
      )}

      {petitions.isPending ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
          <CircularProgress aria-label="Dilekçeler yükleniyor" />
        </Box>
      ) : petitions.isError ? (
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={() => petitions.refetch()}>
              Tekrar dene
            </Button>
          }
        >
          Dilekçeler yüklenemedi.
        </Alert>
      ) : petitions.data.items.length === 0 ? (
        <Typography color="text.secondary">Bu türde dilekçe yok.</Typography>
      ) : (
        <Stack spacing={1.5} component="section" aria-label="Dilekçe listesi">
          {petitions.data.items.map((petition) => (
            <PetitionCard
              key={petition.id}
              petition={petition}
              busy={busyId === petition.id}
              onSign={(id) => sign.mutate(id)}
              onWithdraw={(id) => withdraw.mutate(id)}
            />
          ))}
        </Stack>
      )}
    </Stack>
  );
}
