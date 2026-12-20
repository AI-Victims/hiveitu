import { Box, Divider, Link, List, ListItemButton, Paper, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { useNotificationsQuery } from "../api";
import { formatDateTime, notificationText } from "../eventText";

const MAX_ITEMS = 3;

/** Görünmez ama ekran okuyucunun okuduğu metin. */
const SCREEN_READER_ONLY = {
  position: "absolute",
  width: "1px",
  height: "1px",
  overflow: "hidden",
  clip: "rect(0 0 0 0)",
  whiteSpace: "nowrap",
} as const;

/**
 * Sağ sütundaki "Son bildirimler" kutusu (#367). Öğeye tıklayınca bildirimler sayfası açılır;
 * hedefe gitme ve okundu işaretleme orada yapılır. Bildirim listesiyle aynı sorguyu kullanır.
 */
export function RecentNotificationsCard() {
  const query = useNotificationsQuery();
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <Paper
      variant="outlined"
      component="section"
      aria-labelledby="recent-notifications-title"
      sx={{ borderRadius: 2, overflow: "hidden" }}
    >
      <Typography
        id="recent-notifications-title"
        variant="h6"
        component="h2"
        sx={{ px: 3, py: 1.5 }}
      >
        Son bildirimler
      </Typography>
      <Divider />
      {query.isPending ? (
        <Typography color="text.secondary" variant="body2" sx={{ px: 3, py: 2 }}>
          Yükleniyor…
        </Typography>
      ) : query.isError ? (
        <Typography color="text.secondary" variant="body2" sx={{ px: 3, py: 2 }}>
          Bildirimler yüklenemedi.
        </Typography>
      ) : items.length === 0 ? (
        <Typography color="text.secondary" variant="body2" sx={{ px: 3, py: 2 }}>
          Henüz bildirimin yok.
        </Typography>
      ) : (
        <List disablePadding>
          {items.slice(0, MAX_ITEMS).map((n) => (
            <ListItemButton
              key={n.id}
              component={RouterLink}
              to="/notifications"
              divider
              sx={{ px: 3, py: 1.25 }}
            >
              <Stack direction="row" spacing={1} alignItems="flex-start" sx={{ minWidth: 0 }}>
                <Box
                  aria-hidden
                  sx={{
                    mt: 0.75,
                    width: 8,
                    height: 8,
                    flexShrink: 0,
                    borderRadius: "50%",
                    bgcolor: n.is_read ? "transparent" : "primary.main",
                  }}
                />
                <Stack spacing={0.25} sx={{ minWidth: 0 }}>
                  <Typography variant="body2" sx={{ fontWeight: n.is_read ? 400 : 600 }}>
                    {notificationText(n)}
                    {n.is_read ? null : (
                      <Box component="span" sx={SCREEN_READER_ONLY}>
                        {" (okunmamış)"}
                      </Box>
                    )}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {formatDateTime(n.created_at)}
                  </Typography>
                </Stack>
              </Stack>
            </ListItemButton>
          ))}
        </List>
      )}
      {/* Son öğenin çizgisi zaten var; liste yoksa (boş/hata) altbilgiyi ayrıca ayır. */}
      {items.length === 0 ? <Divider /> : null}
      <Box sx={{ px: 3, py: 1.5 }}>
        <Link component={RouterLink} to="/notifications" variant="body2" underline="hover">
          Tümünü gör
        </Link>
      </Box>
    </Paper>
  );
}
