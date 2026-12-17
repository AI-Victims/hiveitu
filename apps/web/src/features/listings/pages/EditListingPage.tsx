import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Container,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useNavigate, useParams } from "react-router-dom";

import {
  isStudentUser,
  useCurrentUserQuery,
  useListingDetailQuery,
  useUpdateListingMutation,
} from "../api";
import { ListingForm } from "../components/ListingForm";
import { SessionGate } from "../components/SessionGate";
import { errorMessage } from "../errors";
import {
  isListingStarted,
  listingToFormValues,
  toUpdatePayload,
  type ListingFormValues,
} from "../form";

function parseListingId(raw: string | undefined): number | null {
  if (!raw || !/^\d+$/.test(raw)) {
    return null;
  }
  const value = Number(raw);
  return Number.isSafeInteger(value) && value > 0 ? value : null;
}

function EditListingContent({ listingId }: { listingId: number }) {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState("");
  const userQuery = useCurrentUserQuery(true);
  const detailQuery = useListingDetailQuery(listingId, true);
  const updateMutation = useUpdateListingMutation(listingId);

  const isLoading = userQuery.isPending || detailQuery.isPending;

  if (isLoading) {
    return (
      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4 }}>
        <CircularProgress size={22} />
        <Typography color="text.secondary">İlan bilgileri yükleniyor…</Typography>
      </Stack>
    );
  }

  if (userQuery.isError) {
    return (
      <Alert severity="error">
        {errorMessage(userQuery.error, "Kullanıcı bilgileri alınamadı.")}
      </Alert>
    );
  }

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <Alert severity="error">
        {errorMessage(detailQuery.error, "İlan detayı yüklenemedi.")}
      </Alert>
    );
  }

  const listing = detailQuery.data;
  const isStudent = isStudentUser(userQuery.data);
  const started = isListingStarted(listing.starts_at);

  let blockReason = "";
  if (!isStudent || !listing.can_manage) {
    blockReason = "Bu ilanı yalnızca ilanı açan öğrenci düzenleyebilir.";
  } else if (listing.is_removed) {
    blockReason = "Bu ilan bir moderatör tarafından kaldırıldığı için düzenlenemez.";
  } else if (listing.status === "cancelled") {
    blockReason = "İptal edilmiş ilanlar düzenlenemez.";
  } else if (started) {
    blockReason = "Başlangıç zamanı geçmiş ilanlar düzenlenemez.";
  }

  async function handleSubmit(values: ListingFormValues) {
    setServerError("");
    const payload = toUpdatePayload(values, listing);
    if (Object.keys(payload).length === 0) {
      navigate(`/listings/${listing.id}`, { replace: true });
      return;
    }
    try {
      const updated = await updateMutation.mutateAsync(payload);
      navigate(`/listings/${updated.id}`, { replace: true });
    } catch (error) {
      setServerError(errorMessage(error, "İlan güncellenemedi."));
    }
  }

  return (
    <Stack spacing={3}>
      <Box>
        <Button
          component={RouterLink}
          to={`/listings/${listing.id}`}
          startIcon={<ArrowBackIcon />}
        >
          İlana dön
        </Button>
      </Box>

      <Paper variant="outlined" sx={{ p: { xs: 2, md: 3 } }}>
        <Stack spacing={2.5}>
          <Typography variant="h4" component="h1">
            İlanı düzenle
          </Typography>

          {blockReason ? (
            <Alert severity="warning">{blockReason}</Alert>
          ) : (
            <ListingForm
              key={listing.id}
              mode="edit"
              initialValues={listingToFormValues(listing)}
              minCapacity={listing.participant_count}
              submitting={updateMutation.isPending}
              serverError={serverError}
              cancelTo={`/listings/${listing.id}`}
              onSubmit={handleSubmit}
            />
          )}
        </Stack>
      </Paper>
    </Stack>
  );
}

export function EditListingPage() {
  const { listingId } = useParams<{ listingId: string }>();
  const validId = parseListingId(listingId);

  return (
    <SessionGate>
      <Container maxWidth="sm" sx={{ py: { xs: 1, md: 2 } }}>
        {validId === null ? (
          <Stack spacing={2}>
            <Alert severity="error">Geçersiz ilan numarası.</Alert>
            <Box>
              <Button component={RouterLink} to="/listings" startIcon={<ArrowBackIcon />}>
                İlanlara dön
              </Button>
            </Box>
          </Stack>
        ) : (
          <EditListingContent key={validId} listingId={validId} />
        )}
      </Container>
    </SessionGate>
  );
}
