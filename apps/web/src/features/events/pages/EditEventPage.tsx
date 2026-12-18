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

import { useEventDetailQuery, useLocationsQuery, useUpdateEventMutation } from "../api";
import { EventForm } from "../components/EventForm";
import { SessionGate } from "../components/SessionGate";
import { errorMessage } from "../errors";
import { eventToFormValues, toUpdatePayload, type EventFormValues } from "../form";
import { parseEventId } from "../params";

function EditEventContent({ eventId }: { eventId: number }) {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState("");
  const detailQuery = useEventDetailQuery(eventId);
  const locationsQuery = useLocationsQuery();
  const updateMutation = useUpdateEventMutation(eventId);

  if (detailQuery.isPending) {
    return (
      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4 }}>
        <CircularProgress size={22} />
        <Typography color="text.secondary">Etkinlik bilgileri yükleniyor…</Typography>
      </Stack>
    );
  }

  if (detailQuery.isError) {
    return (
      <Alert severity="error">{errorMessage(detailQuery.error, "Etkinlik yüklenemedi.")}</Alert>
    );
  }

  const event = detailQuery.data;
  let blockReason = "";
  if (!event.can_manage) {
    blockReason = "Bu etkinliği düzenleme yetkiniz yok.";
  } else if (event.status === "cancelled") {
    blockReason = "İptal edilmiş etkinlikler düzenlenemez.";
  }

  async function handleSubmit(values: EventFormValues) {
    setServerError("");
    const payload = toUpdatePayload(values, event);
    if (Object.keys(payload).length === 0) {
      navigate(`/events/${event.id}`, { replace: true });
      return;
    }
    try {
      const updated = await updateMutation.mutateAsync(payload);
      navigate(`/events/${updated.id}`, { replace: true });
    } catch (error) {
      setServerError(errorMessage(error, "Etkinlik güncellenemedi."));
    }
  }

  return (
    <Stack spacing={3}>
      <Box>
        <Button component={RouterLink} to={`/events/${event.id}`} startIcon={<ArrowBackIcon />}>
          Etkinliğe dön
        </Button>
      </Box>

      <Paper variant="outlined" sx={{ p: { xs: 2, md: 3 } }}>
        <Stack spacing={2.5}>
          <Typography variant="h4" component="h1">
            Etkinliği düzenle
          </Typography>

          {blockReason ? (
            <Alert severity="warning">{blockReason}</Alert>
          ) : (
            <>
              {locationsQuery.isError ? (
                <Alert severity="error">
                  {errorMessage(locationsQuery.error, "Kampüs lokasyonları yüklenemedi.")}
                </Alert>
              ) : null}
              <EventForm
                key={event.id}
                mode="edit"
                clubName={event.club.name}
                locations={locationsQuery.data ?? []}
                initialValues={eventToFormValues(event)}
                submitting={updateMutation.isPending}
                serverError={serverError}
                cancelTo={`/events/${event.id}`}
                onSubmit={handleSubmit}
              />
            </>
          )}
        </Stack>
      </Paper>
    </Stack>
  );
}

export function EditEventPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const validId = parseEventId(eventId);

  return (
    <SessionGate>
      <Container maxWidth="sm" sx={{ py: { xs: 1, md: 2 } }}>
        {validId === null ? (
          <Stack spacing={2}>
            <Alert severity="error">Geçersiz etkinlik numarası.</Alert>
            <Box>
              <Button component={RouterLink} to="/events" startIcon={<ArrowBackIcon />}>
                Etkinliklere dön
              </Button>
            </Box>
          </Stack>
        ) : (
          <EditEventContent key={validId} eventId={validId} />
        )}
      </Container>
    </SessionGate>
  );
}
