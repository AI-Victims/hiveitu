import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Paper,
  Stack,
  Typography,
} from "@mui/material";

import { useBadgesQuery, type Badge } from "../api";
import { BadgeMedal } from "../components/BadgeMedal";
import { NextBadgeCard } from "../components/NextBadgeCard";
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
          <NextBadgeCard collection={badges.data} />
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
        <Box
          component="ul"
          aria-label={title}
          sx={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(148px, 1fr))",
            columnGap: 2,
            rowGap: 5,
            m: 0,
            px: 2,
            py: 4,
            listStyle: "none",
          }}
        >
          {badges.map((badge) => (
            <Box
              component="li"
              key={`${badge.kind}-${badge.location_id ?? badge.threshold}-${badge.name}`}
              sx={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                textAlign: "center",
                minWidth: 0,
              }}
            >
              <BadgeMedal badge={badge} size={84} />
              <Typography
                sx={{
                  mt: 2,
                  fontWeight: "fontWeightMedium",
                  color: badge.earned_at ? "text.primary" : "text.secondary",
                }}
              >
                {badge.name}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {detail(badge)}
              </Typography>
            </Box>
          ))}
        </Box>
      )}
    </Paper>
  );
}
