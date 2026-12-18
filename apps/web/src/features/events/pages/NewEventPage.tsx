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
import { Link as RouterLink, useNavigate } from "react-router-dom";

import {
  manageableClubs,
  useClubsQuery,
  useCreateEventMutation,
  useLocationsQuery,
} from "../api";
import { EventForm } from "../components/EventForm";
import { SessionGate } from "../components/SessionGate";
import { errorMessage } from "../errors";
import { emptyEventFormValues, toCreatePayload, type EventFormValues } from "../form";

function NewEventContent() {
  const navigate = useNavigate();
  const [serverError, setServerError] = useState("");
  const clubsQuery = useClubsQuery();
  const locationsQuery = useLocationsQuery();
  const createMutation = useCreateEventMutation();

  async function handleSubmit(values: EventFormValues) {
    setServerError("");
    try {
      const created = await createMutation.mutateAsync(toCreatePayload(values));
      navigate(`/events/${created.id}`, { replace: true });
    } catch (error) {
      setServerError(errorMessage(error, "Etkinlik oluşturulamadı."));
    }
  }

  const clubs = manageableClubs(clubsQuery.data);

  return (
    <Container maxWidth="sm" sx={{ py: { xs: 1, md: 2 } }}>
      <Stack spacing={3}>
        <Box>
          <Button component={RouterLink} to="/events" startIcon={<ArrowBackIcon />}>
            Etkinliklere dön
          </Button>
        </Box>

        <Paper variant="outlined" sx={{ p: { xs: 2, md: 3 } }}>
          <Stack spacing={2.5}>
            <Box>
              <Typography variant="h4" component="h1" gutterBottom>
                Yeni etkinlik
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Kulübünüz adına bir kampüs noktasında etkinlik oluşturun. Etkinlik takvimde ve
                haritada görünür.
              </Typography>
            </Box>

            {clubsQuery.isPending ? (
              <Stack direction="row" spacing={1.5} alignItems="center">
                <CircularProgress size={22} />
                <Typography color="text.secondary">Kulüpler yükleniyor…</Typography>
              </Stack>
            ) : clubsQuery.isError ? (
              <Alert
                severity="error"
                action={
                  <Button color="inherit" size="small" onClick={() => void clubsQuery.refetch()}>
                    Tekrar dene
                  </Button>
                }
              >
                {errorMessage(clubsQuery.error, "Kulüpler yüklenemedi.")}
              </Alert>
            ) : clubs.length === 0 ? (
              <Alert severity="info">Etkinlik açabileceğiniz bir kulüp yok.</Alert>
            ) : (
              <>
                {locationsQuery.isError ? (
                  <Alert severity="error">
                    {errorMessage(locationsQuery.error, "Kampüs lokasyonları yüklenemedi.")}
                  </Alert>
                ) : null}
                <EventForm
                  mode="create"
                  clubs={clubs}
                  locations={locationsQuery.data ?? []}
                  initialValues={emptyEventFormValues(clubs)}
                  submitting={createMutation.isPending}
                  serverError={serverError}
                  cancelTo="/events"
                  onSubmit={handleSubmit}
                />
              </>
            )}
          </Stack>
        </Paper>
      </Stack>
    </Container>
  );
}

export function NewEventPage() {
  return (
    <SessionGate>
      <NewEventContent />
    </SessionGate>
  );
}
