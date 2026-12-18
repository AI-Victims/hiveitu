import { List, ListItem, ListItemButton, ListItemText } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { formatEventRange, timeRange } from "../schedule";
import type { EventOut } from "../types";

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
      {events.map((event) => {
        const when = withDate ? formatEventRange(event) : timeRange(event);
        const details = [when, event.club.name, showLocation ? event.location.name : null]
          .filter(Boolean)
          .join(" · ");
        return (
          <ListItem key={event.id} disablePadding>
            <ListItemButton component={RouterLink} to={`/events/${event.id}`}>
              <ListItemText
                primary={event.title}
                secondary={details}
                slotProps={{
                  primary: { sx: { fontWeight: 600, overflowWrap: "anywhere" } },
                  secondary: { sx: { overflowWrap: "anywhere" } },
                }}
              />
            </ListItemButton>
          </ListItem>
        );
      })}
    </List>
  );
}
