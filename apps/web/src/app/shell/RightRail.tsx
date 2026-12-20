import { Box, Stack } from "@mui/material";

import { TodayEventsCard } from "../../features/events";
import { RecentNotificationsCard } from "../../features/notifications";

/** Sağ sütun genişliği; çok geniş ekranda (≥ xl) sayfayı doldurmak için büyür. */
export const RIGHT_RAIL_WIDTH = { lg: 350, xl: 400 } as const;

/**
 * Geniş ekranda (≥ lg) sağ sütun, X web düzenindeki gibi (#367): menü + içerik + sağ sütun
 * birlikte ortalanır, sağ taraf boş kalmaz. Kutular feature'ların `index.ts`'inden gelir.
 * Yalnızca oturum açıkken çizilir; dar ekranlarda gizlidir.
 */
export function RightRail() {
  return (
    <Box
      component="aside"
      aria-label="Özet"
      sx={{
        display: { xs: "none", lg: "block" },
        width: RIGHT_RAIL_WIDTH,
        flexShrink: 0,
        position: "sticky",
        top: 0,
        alignSelf: "flex-start",
        maxHeight: "100dvh",
        overflowY: "auto",
        px: 3,
        py: 2,
      }}
    >
      <Stack spacing={2}>
        <TodayEventsCard />
        <RecentNotificationsCard />
      </Stack>
    </Box>
  );
}
