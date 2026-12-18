import { Alert, Box, Button, CircularProgress, Paper, Stack, Typography } from "@mui/material";

import { useEventListQuery, type EventListFilter } from "../api";
import { errorMessage } from "../errors";
import { addDays, formatWeekLabel, groupEventsByDay, startOfWeek, weekRange } from "../schedule";
import { EventList } from "./EventList";

interface EventCalendarProps {
  weekStart: Date;
  onWeekChange: (weekStart: Date) => void;
  happeningNow: boolean;
}

export function EventCalendar({ weekStart, onWeekChange, happeningNow }: EventCalendarProps) {
  const now = new Date();
  const currentWeek = startOfWeek(now);
  const filter: EventListFilter = happeningNow
    ? { kind: "happening_now" }
    : { kind: "week", ...weekRange(weekStart) };
  const query = useEventListQuery(filter);
  const sections = query.data
    ? groupEventsByDay(query.data, happeningNow ? now : weekStart)
    : [];
  const isCurrentWeek = weekStart.getTime() === currentWeek.getTime();

  return (
    <Stack spacing={2}>
      {happeningNow ? (
        <Typography variant="h6" component="h2">
          Şu an gerçekleşen etkinlikler
        </Typography>
      ) : (
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "stretch", sm: "center" }}
          gap={1.5}
        >
          <Typography variant="h6" component="h2" aria-live="polite">
            {formatWeekLabel(weekStart)}
          </Typography>
          <Stack direction="row" flexWrap="wrap" gap={1} role="group" aria-label="Hafta seçimi">
            <Button
              type="button"
              variant="outlined"
              onClick={() => onWeekChange(addDays(weekStart, -7))}
            >
              Önceki hafta
            </Button>
            <Button
              type="button"
              variant="outlined"
              disabled={isCurrentWeek}
              onClick={() => onWeekChange(currentWeek)}
            >
              Bu hafta
            </Button>
            <Button
              type="button"
              variant="outlined"
              onClick={() => onWeekChange(addDays(weekStart, 7))}
            >
              Sonraki hafta
            </Button>
          </Stack>
        </Stack>
      )}

      {query.isPending ? (
        <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4 }}>
          <CircularProgress size={22} />
          <Typography color="text.secondary">Etkinlikler yükleniyor…</Typography>
        </Stack>
      ) : query.isError ? (
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={() => void query.refetch()}>
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(query.error, "Etkinlikler yüklenemedi.")}
        </Alert>
      ) : sections.length === 0 ? (
        <Alert severity="info">
          {happeningNow ? "Şu an gerçekleşen etkinlik yok." : "Seçili haftada etkinlik yok."}
        </Alert>
      ) : (
        <Stack spacing={2}>
          {sections.map((section) => (
            <Paper key={section.key} variant="outlined" component="section">
              <Box sx={{ px: 2, pt: 1.5 }}>
                <Typography variant="subtitle1" component="h3" sx={{ fontWeight: 700 }}>
                  {section.title}
                </Typography>
              </Box>
              <EventList events={section.events} />
            </Paper>
          ))}
        </Stack>
      )}
    </Stack>
  );
}
