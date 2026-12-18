import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Container,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import { useCancelEventMutation, useEventDetailQuery } from "../api";
import { SessionGate } from "../components/SessionGate";
import { errorMessage } from "../errors";
import { formatEventRange } from "../schedule";
import { parseEventId } from "../params";

function BackToEvents() {
  return (
    <Box>
      <Button component={RouterLink} to="/events" startIcon={<ArrowBackIcon />}>
        Etkinliklere dön
      </Button>
    </Box>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <Box>
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Typography variant="body1" sx={{ overflowWrap: "anywhere" }}>
        {value}
      </Typography>
    </Box>
  );
}

function EventDetailBody({ eventId }: { eventId: number }) {
  const [dialogOpen, setDialogOpen] = useState(false);
  const [actionError, setActionError] = useState("");
  const detailQuery = useEventDetailQuery(eventId);
  const cancelMutation = useCancelEventMutation(eventId);

  if (detailQuery.isPending) {
    return (
      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4 }}>
        <CircularProgress size={22} />
        <Typography color="text.secondary">Etkinlik yükleniyor…</Typography>
      </Stack>
    );
  }

  if (detailQuery.isError) {
    return (
      <Stack spacing={2}>
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={() => void detailQuery.refetch()}>
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(detailQuery.error, "Etkinlik yüklenemedi.")}
        </Alert>
        <BackToEvents />
      </Stack>
    );
  }

  const event = detailQuery.data;
  const isCancelled = event.status === "cancelled";
  const canManage = event.can_manage && !isCancelled;

  async function handleConfirmCancel() {
    setActionError("");
    try {
      await cancelMutation.mutateAsync();
    } catch (error) {
      setActionError(errorMessage(error, "Etkinlik iptal edilemedi."));
    } finally {
      setDialogOpen(false);
    }
  }

  return (
    <Stack spacing={3}>
      <BackToEvents />

      {isCancelled ? <Alert severity="warning">Bu etkinlik iptal edildi.</Alert> : null}
      {actionError ? <Alert severity="error">{actionError}</Alert> : null}

      <Paper variant="outlined" sx={{ p: { xs: 2, md: 3 } }}>
        <Stack spacing={2.5}>
          <Typography variant="h4" component="h1" sx={{ overflowWrap: "anywhere" }}>
            {event.title}
          </Typography>

          <Stack spacing={1.5}>
            <DetailRow label="Kulüp" value={event.club.name} />
            <DetailRow label="Yer" value={event.location.name} />
            <DetailRow label="Zaman" value={formatEventRange(event)} />
          </Stack>

          {event.description ? (
            <Box>
              <Divider sx={{ mb: 2 }} />
              <Typography variant="body1" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
                {event.description}
              </Typography>
            </Box>
          ) : null}

          {canManage ? (
            <Stack direction="row" flexWrap="wrap" gap={1.5}>
              <Button component={RouterLink} to={`/events/${event.id}/edit`} variant="outlined">
                Düzenle
              </Button>
              <Button
                type="button"
                variant="outlined"
                color="error"
                disabled={cancelMutation.isPending}
                onClick={() => setDialogOpen(true)}
              >
                İptal et
              </Button>
            </Stack>
          ) : null}
        </Stack>
      </Paper>

      <Dialog
        open={dialogOpen}
        onClose={() => {
          if (!cancelMutation.isPending) {
            setDialogOpen(false);
          }
        }}
        aria-labelledby="cancel-event-dialog-title"
        aria-describedby="cancel-event-dialog-description"
      >
        <DialogTitle id="cancel-event-dialog-title">Etkinliği iptal et</DialogTitle>
        <DialogContent>
          <Typography id="cancel-event-dialog-description" variant="body2" color="text.secondary">
            Bu etkinliği iptal etmek istediğinize emin misiniz? İptal edilen etkinlik takvimden ve
            haritadan kaldırılır; bu işlem geri alınamaz.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2, flexWrap: "wrap", gap: 1 }}>
          <Button
            type="button"
            variant="outlined"
            disabled={cancelMutation.isPending}
            onClick={() => setDialogOpen(false)}
          >
            Vazgeç
          </Button>
          <Button
            type="button"
            variant="contained"
            color="error"
            disabled={cancelMutation.isPending}
            onClick={() => void handleConfirmCancel()}
          >
            Evet, iptal et
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}

export function EventDetailPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const validId = parseEventId(eventId);

  return (
    <SessionGate>
      <Container maxWidth="md" sx={{ py: { xs: 1, md: 2 } }}>
        {validId === null ? (
          <Stack spacing={2}>
            <Alert severity="error">Geçersiz etkinlik numarası.</Alert>
            <BackToEvents />
          </Stack>
        ) : (
          <EventDetailBody key={validId} eventId={validId} />
        )}
      </Container>
    </SessionGate>
  );
}
