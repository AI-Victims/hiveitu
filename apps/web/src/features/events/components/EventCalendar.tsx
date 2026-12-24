import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  IconButton,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { EmptyState } from "../../../components/EmptyState";
import { manageableClubs, useClubsQuery, useEventListQuery, type EventListFilter } from "../api";
import { errorMessage } from "../errors";
import {
  addDays,
  formatWeekLabel,
  groupEventsByDay,
  startOfWeek,
  todayRange,
  weekRange,
} from "../schedule";
import { EventList } from "./EventList";
import type { EventScope } from "./ScopePills";

interface EventCalendarProps {
  weekStart: Date;
  onWeekChange: (weekStart: Date) => void;
  scope: EventScope;
}

const SCOPE_TITLE: Record<Exclude<EventScope, "week">, string> = {
  today: "Bugünkü etkinlikler",
  now: "Şu an gerçekleşen etkinlikler",
};

const EMPTY_TITLE: Record<EventScope, string> = {
  week: "Seçili haftada etkinlik yok",
  today: "Bugün etkinlik yok",
  now: "Şu an gerçekleşen etkinlik yok",
};

export function EventCalendar({ weekStart, onWeekChange, scope }: EventCalendarProps) {
  const now = new Date();
  const currentWeek = startOfWeek(now);
  // Bugünün aralığı sayfa açıkken sabit kalır; her çizimde yeni sorgu anahtarı üretilmez.
  const [today] = useState(() => todayRange(now));
  const filter: EventListFilter =
    scope === "now"
      ? { kind: "happening_now" }
      : scope === "today"
        ? { kind: "day", ...today }
        : { kind: "week", ...weekRange(weekStart) };
  const query = useEventListQuery(filter);
  const sections = query.data
    ? groupEventsByDay(query.data, scope === "week" ? weekStart : now)
    : [];
  const isCurrentWeek = weekStart.getTime() === currentWeek.getTime();
  const clubsQuery = useClubsQuery();
  // Geçmiş haftaya etkinlik eklenemez; "bugün" ve "şu an" da yeni etkinlik için dar.
  const canAdd =
    scope === "week" && weekStart >= currentWeek && manageableClubs(clubsQuery.data).length > 0;

  return (
    <Stack spacing={2}>
      {scope === "week" ? (
        <Stack direction="row" alignItems="center" gap={0.5} role="group" aria-label="Hafta seçimi">
          <IconButton aria-label="Önceki hafta" onClick={() => onWeekChange(addDays(weekStart, -7))}>
            <ChevronLeftIcon />
          </IconButton>
          <Typography
            variant="subtitle1"
            component="h2"
            aria-live="polite"
            sx={{ fontSize: "1rem", fontWeight: 600, minWidth: { sm: 170 }, textAlign: "center" }}
          >
            {formatWeekLabel(weekStart)}
          </Typography>
          <IconButton aria-label="Sonraki hafta" onClick={() => onWeekChange(addDays(weekStart, 7))}>
            <ChevronRightIcon />
          </IconButton>
          {isCurrentWeek ? null : (
            <Button size="small" variant="text" onClick={() => onWeekChange(currentWeek)}>
              Bu hafta
            </Button>
          )}
        </Stack>
      ) : (
        <Typography variant="subtitle1" component="h2" sx={{ fontSize: "1rem", fontWeight: 600 }}>
          {SCOPE_TITLE[scope]}
        </Typography>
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
        <EmptyState
          // Boş haftalar arasında metin aynı kalır; anahtar yeniden duyurulmasını sağlar.
          key={`${scope}-${weekStart.getTime()}`}
          illustration="events"
          title={EMPTY_TITLE[scope]}
          headingLevel="h3"
          action={
            canAdd ? (
              <Button component={RouterLink} to="/events/new" variant="contained">
                Etkinlik ekle
              </Button>
            ) : undefined
          }
        />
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
