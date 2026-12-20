import {
  Alert,
  Box,
  Button,
  CircularProgress,
  MenuItem,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { lazy, Suspense, useMemo, useState } from "react";

import { useEventListQuery, useLocationsQuery } from "../api";
import { errorMessage } from "../errors";
import { eventsByLocation, todayRange } from "../schedule";
import { EventList } from "./EventList";
import type { EventScope } from "./ScopePills";

const CampusMap = lazy(() => import("./CampusMap"));

function Loading({ text }: { text: string }) {
  return (
    <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4 }}>
      <CircularProgress size={22} />
      <Typography color="text.secondary">{text}</Typography>
    </Stack>
  );
}

function CountBadge({ count }: { count: number }) {
  return (
    <Box
      component="span"
      aria-hidden
      sx={{
        flexShrink: 0,
        minWidth: 22,
        height: 22,
        px: 0.75,
        borderRadius: 9999,
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        fontSize: 12,
        fontWeight: 700,
        bgcolor: "primary.main",
        color: "primary.contrastText",
      }}
    >
      {count}
    </Box>
  );
}

export function EventsMapView({ scope }: { scope: EventScope }) {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const locationsQuery = useLocationsQuery();
  // "Hafta" haritada yaklaşan tüm etkinliklerdir (önceki davranış); "Bugün" yalnızca bugünkü.
  const [today] = useState(() => todayRange(new Date()));
  const eventsQuery = useEventListQuery(
    scope === "now"
      ? { kind: "happening_now" }
      : scope === "today"
        ? { kind: "day", ...today }
        : { kind: "upcoming" },
  );

  const byLocation = useMemo(() => eventsByLocation(eventsQuery.data ?? []), [eventsQuery.data]);
  const eventCounts = useMemo(() => {
    const counts = new Map<number, number>();
    for (const [locationId, events] of byLocation) {
      counts.set(locationId, events.length);
    }
    return counts;
  }, [byLocation]);

  if (locationsQuery.isPending) {
    return <Loading text="Kampüs haritası yükleniyor…" />;
  }

  if (locationsQuery.isError) {
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" size="small" onClick={() => void locationsQuery.refetch()}>
            Tekrar dene
          </Button>
        }
      >
        {errorMessage(locationsQuery.error, "Kampüs lokasyonları yüklenemedi.")}
      </Alert>
    );
  }

  const locations = locationsQuery.data;
  if (locations.length === 0) {
    return <Alert severity="info">Haritada gösterilecek kampüs lokasyonu yok.</Alert>;
  }

  const selected = locations.find((location) => location.id === selectedId) ?? null;
  const selectedEvents = selected ? (byLocation.get(selected.id) ?? []) : [];

  return (
    <Box
      sx={{
        display: "grid",
        gridTemplateColumns: { xs: "minmax(0, 1fr)", md: "minmax(0, 3fr) minmax(0, 2fr)" },
        gap: 2,
      }}
    >
      <Box
        role="region"
        aria-label="Kampüs haritası"
        sx={{
          height: { xs: "50vh", md: "65vh" },
          minWidth: 0,
          borderRadius: 1,
          overflow: "hidden",
          border: 1,
          borderColor: "divider",
        }}
      >
        <Suspense fallback={<Loading text="Harita yükleniyor…" />}>
          <CampusMap
            locations={locations}
            eventCounts={eventCounts}
            selectedId={selectedId}
            onSelect={setSelectedId}
          />
        </Suspense>
      </Box>

      <Paper
        variant="outlined"
        component="section"
        aria-label="Seçili nokta"
        sx={{ p: 2, minWidth: 0 }}
      >
        <Stack spacing={2}>
          <TextField
            id="events-map-location"
            select
            label="Lokasyon seçin"
            value={selectedId === null ? "" : String(selectedId)}
            onChange={(event) =>
              setSelectedId(event.target.value ? Number(event.target.value) : null)
            }
            slotProps={{
              inputLabel: { shrink: true },
              select: {
                displayEmpty: true,
                // Seçili değerde yalnızca ad; uzun adlar üç noktayla kısalır (#367).
                renderValue: (value) => {
                  const location = locations.find((l) => String(l.id) === value);
                  return location ? location.name : "Seçiniz";
                },
                MenuProps: { slotProps: { paper: { sx: { maxHeight: 420 } } } },
              },
            }}
            fullWidth
          >
            <MenuItem value="">Seçiniz</MenuItem>
            {locations.map((location) => {
              const count = eventCounts.get(location.id) ?? 0;
              return (
                <MenuItem
                  key={location.id}
                  value={String(location.id)}
                  aria-label={count > 0 ? `${location.name}, ${count} etkinlik` : location.name}
                  sx={{ gap: 1.5, justifyContent: "space-between" }}
                >
                  <Box
                    component="span"
                    sx={{ minWidth: 0, overflow: "hidden", textOverflow: "ellipsis" }}
                  >
                    {location.name}
                  </Box>
                  {/* Etkinlik sayısı metin yerine küçük bir rozet; etkinliği olmayanlarda yok. */}
                  {count > 0 ? <CountBadge count={count} /> : null}
                </MenuItem>
              );
            })}
          </TextField>

          {eventsQuery.isError ? (
            <Alert
              severity="error"
              action={
                <Button color="inherit" size="small" onClick={() => void eventsQuery.refetch()}>
                  Tekrar dene
                </Button>
              }
            >
              {errorMessage(eventsQuery.error, "Etkinlikler yüklenemedi.")}
            </Alert>
          ) : null}

          {selected ? (
            <Stack spacing={1}>
              <Typography variant="h6" component="h2" sx={{ overflowWrap: "anywhere" }}>
                {selected.name}
              </Typography>
              {eventsQuery.isPending ? (
                <Loading text="Etkinlikler yükleniyor…" />
              ) : selectedEvents.length > 0 ? (
                <EventList events={selectedEvents} withDate showLocation={false} />
              ) : eventsQuery.isSuccess ? (
                <Typography color="text.secondary">Bu noktada etkinlik yok.</Typography>
              ) : null}
            </Stack>
          ) : (
            <Typography color="text.secondary">
              {scope === "now"
                ? "Şu an etkinlik olan noktaları görmek için haritadan veya listeden bir nokta seçin."
                : scope === "today"
                  ? "Bugünkü etkinlikleri görmek için haritadan veya listeden bir nokta seçin."
                  : "Yaklaşan etkinlikleri görmek için haritadan veya listeden bir nokta seçin."}
            </Typography>
          )}
        </Stack>
      </Paper>
    </Box>
  );
}
