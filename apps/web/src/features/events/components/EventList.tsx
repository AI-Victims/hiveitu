import PlaceOutlined from "@mui/icons-material/PlaceOutlined";
import Schedule from "@mui/icons-material/Schedule";
import type { SvgIconComponent } from "@mui/icons-material";
import { List, ListItem, ListItemButton, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { formatEventRange, timeRange } from "../schedule";
import type { EventOut } from "../types";
import { ClubBadge } from "./ClubBadge";

interface EventListProps {
  events: EventOut[];
  /** Takvimde gün başlığı zaten var; harita panelinde tarih de gösterilir. */
  withDate?: boolean;
  /** Harita panelinde lokasyon zaten başlıkta yazar. */
  showLocation?: boolean;
}

export function EventList({ events, withDate = false, showLocation = true }: EventListProps) {
  return (
    <List disablePadding>
      {events.map((event) => (
        <ListItem key={event.id} disablePadding>
          <ListItemButton
            component={RouterLink}
            to={`/events/${event.id}`}
            sx={{ alignItems: "flex-start", gap: 1.5 }}
          >
            <ClubBadge club={event.club} />
            <Stack spacing={0.25} sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
              <Typography sx={{ fontWeight: 600 }}>{event.title}</Typography>
              <Detail Icon={Schedule} text={withDate ? formatEventRange(event) : timeRange(event)} />
              {showLocation ? <Detail Icon={PlaceOutlined} text={event.location.name} /> : null}
              <Typography variant="body2" color="text.secondary">
                {event.club.name}
              </Typography>
            </Stack>
          </ListItemButton>
        </ListItem>
      ))}
    </List>
  );
}

function Detail({ Icon, text }: { Icon: SvgIconComponent; text: string }) {
  return (
    <Stack direction="row" spacing={0.5} sx={{ color: "text.secondary" }}>
      <Icon fontSize="inherit" sx={{ mt: "0.2em", flexShrink: 0 }} />
      <Typography variant="body2" sx={{ minWidth: 0 }}>
        {text}
      </Typography>
    </Stack>
  );
}
