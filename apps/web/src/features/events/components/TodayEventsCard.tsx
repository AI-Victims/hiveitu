import { Box, Divider, Link, List, ListItemButton, Paper, Stack, Typography } from "@mui/material";
import { useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { useEventListQuery } from "../api";
import { timeRange, todayRange } from "../schedule";

const MAX_ITEMS = 5;

/**
 * Sağ sütundaki "Bugün" kutusu (#367): bugünkü etkinliklerin ilk birkaçı, saatiyle.
 * Kabuk yalnızca oturum açıkken ve geniş ekranda çizer.
 */
export function TodayEventsCard() {
  const [range, setRange] = useState(() => todayRange(new Date()));
  // Sekme gece yarısını geçerek açık kalırsa kutu yeni güne geçer.
  useEffect(() => {
    const timer = setTimeout(
      () => setRange(todayRange(new Date())),
      Math.max(0, Date.parse(range.to) - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [range.to]);
  const query = useEventListQuery({ kind: "day", ...range });
  const events = query.data ?? [];

  return (
    <Paper
      variant="outlined"
      component="section"
      aria-labelledby="today-events-title"
      sx={{ borderRadius: 2, overflow: "hidden" }}
    >
      <Typography id="today-events-title" variant="h6" component="h2" sx={{ px: 3, py: 1.5 }}>
        Bugün
      </Typography>
      <Divider />
      {query.isPending ? (
        <Typography color="text.secondary" variant="body2" sx={{ px: 3, py: 2 }}>
          Yükleniyor…
        </Typography>
      ) : query.isError ? (
        <Typography color="text.secondary" variant="body2" sx={{ px: 3, py: 2 }}>
          Etkinlikler yüklenemedi.
        </Typography>
      ) : events.length === 0 ? (
        <Typography color="text.secondary" variant="body2" sx={{ px: 3, py: 2 }}>
          Bugün etkinlik yok.
        </Typography>
      ) : (
        <List disablePadding>
          {events.slice(0, MAX_ITEMS).map((event) => (
            <ListItemButton
              key={event.id}
              component={RouterLink}
              to={`/events/${event.id}`}
              divider
              sx={{ px: 3, py: 1.25 }}
            >
              <Stack spacing={0.25} sx={{ minWidth: 0 }}>
                <Typography variant="caption" color="text.secondary">
                  {timeRange(event)}
                </Typography>
                <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap>
                  {event.title}
                </Typography>
              </Stack>
            </ListItemButton>
          ))}
        </List>
      )}
      {/* Son öğenin çizgisi zaten var; liste yoksa (boş/hata) altbilgiyi ayrıca ayır. */}
      {events.length === 0 ? <Divider /> : null}
      <Box sx={{ px: 3, py: 1.5 }}>
        <Link component={RouterLink} to="/events" variant="body2" underline="hover">
          Tüm etkinlikler
        </Link>
      </Box>
    </Paper>
  );
}
