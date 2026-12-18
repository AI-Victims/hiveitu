import AddIcon from "@mui/icons-material/Add";
import {
  Box,
  Button,
  Container,
  FormControlLabel,
  Stack,
  Switch,
  Tab,
  Tabs,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { manageableClubs, useClubsQuery } from "../api";
import { EventCalendar } from "../components/EventCalendar";
import { EventsMapView } from "../components/EventsMapView";
import { SessionGate } from "../components/SessionGate";
import { startOfWeek } from "../schedule";

type View = "calendar" | "map";

function EventsContent() {
  const [view, setView] = useState<View>("calendar");
  const [happeningNow, setHappeningNow] = useState(false);
  const [weekStart, setWeekStart] = useState(() => startOfWeek(new Date()));
  const clubsQuery = useClubsQuery();
  const canCreate = manageableClubs(clubsQuery.data).length > 0;

  return (
    <Container maxWidth="lg" sx={{ py: { xs: 1, md: 2 } }}>
      <Stack spacing={3}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "stretch", sm: "center" }}
          gap={2}
        >
          <Box>
            <Typography variant="h4" component="h1">
              Etkinlikler
            </Typography>
            <Typography color="text.secondary" variant="body2">
              Kulüp etkinliklerini haftalık takvimde veya kampüs haritasında inceleyin.
            </Typography>
          </Box>
          {canCreate ? (
            <Button
              component={RouterLink}
              to="/events/new"
              variant="contained"
              startIcon={<AddIcon />}
              sx={{ alignSelf: { xs: "stretch", sm: "center" } }}
            >
              Etkinlik oluştur
            </Button>
          ) : null}
        </Stack>

        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "stretch", sm: "center" }}
          gap={1}
        >
          <Tabs
            value={view}
            onChange={(_event, next: View) => setView(next)}
            aria-label="Etkinlik görünümü"
          >
            <Tab
              value="calendar"
              label="Takvim"
              id="events-tab-calendar"
              aria-controls="events-panel"
            />
            <Tab value="map" label="Harita" id="events-tab-map" aria-controls="events-panel" />
          </Tabs>
          <FormControlLabel
            control={
              <Switch
                checked={happeningNow}
                onChange={(event) => setHappeningNow(event.target.checked)}
              />
            }
            label="Şu an gerçekleşenler"
          />
        </Stack>

        <Box
          role="tabpanel"
          id="events-panel"
          aria-labelledby={view === "calendar" ? "events-tab-calendar" : "events-tab-map"}
        >
          {view === "calendar" ? (
            <EventCalendar
              weekStart={weekStart}
              onWeekChange={setWeekStart}
              happeningNow={happeningNow}
            />
          ) : (
            <EventsMapView happeningNow={happeningNow} />
          )}
        </Box>
      </Stack>
    </Container>
  );
}

export function EventsPage() {
  return (
    <SessionGate>
      <EventsContent />
    </SessionGate>
  );
}
