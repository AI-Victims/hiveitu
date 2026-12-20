import CheckCircle from "@mui/icons-material/CheckCircle";
import LockOutlined from "@mui/icons-material/LockOutlined";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Paper,
  Stack,
  Typography,
} from "@mui/material";

import { useBadgesQuery, type Badge } from "../api";
import { errorMessage } from "../errors";
import {
  activityBadgeDetail,
  earnedCount,
  locationBadgeDetail,
} from "../format";

export const CHECK_IN_NOTE =
  "Lokasyon rozetleri kampüste check-in yaparak kazanılır. Check-in konumunuzu kullandığı için yalnızca mobil uygulamadan yapılır.";

/** Web "Rozetlerim" sayfası (#373): mobildeki koleksiyonun aynısı, check-in düğmesi olmadan. */
export function BadgesPage() {
  const badges = useBadgesQuery();

  return (
    <Box sx={{ width: "100%" }}>
      <Stack spacing={0.5} sx={{ mb: 3 }}>
        <Typography variant="h4" component="h1">
          Rozetlerim
        </Typography>
        <Typography color="text.secondary">{CHECK_IN_NOTE}</Typography>
      </Stack>

      {badges.isPending ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
          <CircularProgress aria-label="Rozetler yükleniyor" />
        </Box>
      ) : badges.isError ? (
        <Alert
          severity="error"
          action={
            <Button
              color="inherit"
              size="small"
              onClick={() => void badges.refetch()}
            >
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(badges.error)}
        </Alert>
      ) : (
        <Stack spacing={3}>
          <BadgeSection
            title={`Aktivite rozetleri (${earnedCount(badges.data.activity_badges)}/${badges.data.activity_badges.length})`}
            badges={badges.data.activity_badges}
            detail={(badge) =>
              activityBadgeDetail(badge, badges.data.visited_count)
            }
          />
          <BadgeSection
            title={`Lokasyon rozetleri (${earnedCount(badges.data.location_badges)}/${badges.data.location_badges.length})`}
            badges={badges.data.location_badges}
            detail={locationBadgeDetail}
          />
        </Stack>
      )}
    </Box>
  );
}

function BadgeSection({
  title,
  badges,
  detail,
}: {
  title: string;
  badges: Badge[];
  detail: (badge: Badge) => string;
}) {
  return (
    <Paper variant="outlined" component="section" aria-label={title}>
      <Typography variant="h6" component="h2" sx={{ px: 2, pt: 1.5 }}>
        {title}
      </Typography>
      {badges.length === 0 ? (
        <Typography color="text.secondary" sx={{ px: 2, py: 1.5 }}>
          Henüz rozet yok.
        </Typography>
      ) : (
        <List aria-label={title}>
          {badges.map((badge) => (
            <ListItem
              key={`${badge.kind}-${badge.location_id ?? badge.threshold}-${badge.name}`}
            >
              <ListItemIcon sx={{ minWidth: 40 }}>
                {badge.earned_at ? (
                  <CheckCircle color="primary" aria-hidden />
                ) : (
                  <LockOutlined sx={{ color: "text.disabled" }} aria-hidden />
                )}
              </ListItemIcon>
              <ListItemText
                primary={badge.name}
                secondary={detail(badge)}
                slotProps={{
                  primary: {
                    sx: badge.earned_at
                      ? undefined
                      : { color: "text.secondary" },
                  },
                }}
              />
            </ListItem>
          ))}
        </List>
      )}
    </Paper>
  );
}
