import { Box, LinearProgress, Paper, Typography } from "@mui/material";

import type { BadgeCollection } from "../api";
import { nextActivityBadge, nextBadgeProgress } from "../format";
import { BadgeMedal } from "./BadgeMedal";

/** Sıradaki aktivite rozeti ve ilerleme; hepsi kazanıldıysa bunu söyler (#463). */
export function NextBadgeCard({ collection }: { collection: BadgeCollection }) {
  if (collection.activity_badges.length === 0) return null;

  const next = nextActivityBadge(
    collection.activity_badges,
    collection.visited_count,
  );
  if (!next) {
    return (
      <Paper variant="outlined" sx={{ p: 4 }}>
        <Typography sx={{ fontWeight: "fontWeightBold" }}>
          Bütün aktivite rozetlerini kazandınız.
        </Typography>
      </Paper>
    );
  }

  const title = `Sıradaki: ${next.badge.name}`;
  return (
    <Paper
      variant="outlined"
      component="section"
      aria-label={title}
      sx={{ p: 4, display: "flex", alignItems: "center", gap: 4 }}
    >
      <BadgeMedal badge={next.badge} size={68} preview />
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography variant="h6" component="h2">
          {title}
        </Typography>
        <LinearProgress
          variant="determinate"
          aria-label={`${next.badge.name} ilerlemesi`}
          aria-valuemin={0}
          aria-valuemax={next.threshold}
          aria-valuenow={next.visited}
          value={(100 * next.visited) / next.threshold}
          sx={{ my: 2, height: 8, borderRadius: 1 }}
        />
        <Typography variant="body2" color="text.secondary">
          {nextBadgeProgress(next)}
        </Typography>
      </Box>
    </Paper>
  );
}
