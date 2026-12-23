import {
  Box,
  Button,
  Card,
  CardActions,
  CardContent,
  Chip,
  LinearProgress,
  Link,
  Stack,
  Typography,
} from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import {
  categoryLabel,
  formatListingDateTime,
  isListingStarted,
  remainingSpots,
  type ListingOut,
} from "../form";
import { ListingCover } from "./ListingCover";

interface ListingCardProps {
  listing: ListingOut;
  canParticipate: boolean;
  pendingAction?: "join" | "leave" | null;
  onJoin?: (listingId: number) => void;
  onLeave?: (listingId: number) => void;
}

export function ListingCard({
  listing,
  canParticipate,
  pendingAction = null,
  onJoin,
  onLeave,
}: ListingCardProps) {
  const started = isListingStarted(listing.starts_at);
  const remaining = remainingSpots(listing);
  const progress = Math.min(
    100,
    Math.round((listing.participant_count / Math.max(1, listing.capacity)) * 100),
  );
  const isCancelled = listing.status === "cancelled";
  const showParticipationControls =
    canParticipate && !listing.can_manage && !listing.is_removed && !started;
  const isPending = pendingAction !== null;

  return (
    <Card
      variant="outlined"
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
      }}
    >
      <ListingCover category={listing.category} dimmed={isCancelled} />
      <CardContent sx={{ flexGrow: 1 }}>
        <Stack spacing={1.5}>
          <Stack direction="row" flexWrap="wrap" gap={1}>
            <Chip label={categoryLabel(listing.category)} color="primary" size="small" />
            {isCancelled ? (
              <Chip label="İptal edildi" color="error" size="small" />
            ) : started ? (
              <Chip label="Zamanı geçti" color="default" size="small" />
            ) : remaining === 0 ? (
              <Chip label="Dolu" color="warning" size="small" />
            ) : null}
            {listing.can_manage ? (
              <Chip label="İlanım" color="info" variant="outlined" size="small" />
            ) : listing.is_participant ? (
              <Chip label="Katıldın" color="success" variant="outlined" size="small" />
            ) : null}
          </Stack>

          <Typography variant="h6" component="h2" sx={{ overflowWrap: "anywhere" }}>
            <Link
              component={RouterLink}
              to={`/listings/${listing.id}`}
              underline="hover"
              color="inherit"
            >
              {listing.title}
            </Link>
          </Typography>

          <Stack spacing={0.5}>
            <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
              Yer: {listing.place}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Zaman: {formatListingDateTime(listing.starts_at)}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
              Açan: {listing.author.full_name}
            </Typography>
          </Stack>

          <Box>
            <Stack
              direction="row"
              justifyContent="space-between"
              alignItems="center"
              flexWrap="wrap"
              gap={1}
              sx={{ mb: 0.5 }}
            >
              <Typography variant="body2" fontWeight={600}>
                Doluluk: {listing.participant_count}/{listing.capacity}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {remaining > 0 ? `${remaining} boş yer` : "Boş yer yok"}
              </Typography>
            </Stack>
            <LinearProgress
              variant="determinate"
              value={progress}
              color={remaining === 0 ? "warning" : "primary"}
              aria-label="İlan doluluk oranı"
            />
          </Box>
        </Stack>
      </CardContent>

      <CardActions sx={{ px: 2, pb: 2, pt: 0, flexWrap: "wrap", gap: 1 }}>
        <Button component={RouterLink} to={`/listings/${listing.id}`} variant="outlined">
          Detay
        </Button>

        {showParticipationControls ? (
          listing.is_participant ? (
            <Button
              type="button"
              variant="outlined"
              color="warning"
              disabled={isPending}
              onClick={() => onLeave?.(listing.id)}
            >
              {pendingAction === "leave" ? "Ayrılıyor…" : "Ayrıl"}
            </Button>
          ) : !isCancelled ? (
            remaining > 0 ? (
              <Button
                type="button"
                variant="contained"
                disabled={isPending}
                onClick={() => onJoin?.(listing.id)}
              >
                {pendingAction === "join" ? "Katılıyor…" : "Katıl"}
              </Button>
            ) : (
              <Button type="button" variant="contained" disabled>
                Dolu
              </Button>
            )
          ) : null
        ) : null}
      </CardActions>
    </Card>
  );
}
