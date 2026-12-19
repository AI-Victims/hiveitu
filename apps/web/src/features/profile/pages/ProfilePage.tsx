import VisibilityOffOutlined from "@mui/icons-material/VisibilityOffOutlined";
import VisibilityOutlined from "@mui/icons-material/VisibilityOutlined";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Link,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  Paper,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import type { ReactNode } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import { categoryLabel, formatListingDateTime } from "../../listings";
import {
  useHideLocationBadgesMutation,
  useMeQuery,
  useProfileQuery,
  type Profile,
} from "../api";
import { errorMessage } from "../errors";
import { badgeDetail, badgeKey } from "../format";

function parseUserId(value: string | undefined): number | null | "invalid" {
  if (value === undefined) {
    return null;
  }
  const id = Number(value);
  return Number.isInteger(id) && id > 0 ? id : "invalid";
}

/**
 * `/profile` giriş yapan kişinin, `/profile/:userId` başka birinin profilini gösterir (FR-38).
 * Kendi profilinde lokasyon rozetlerini başkalarından gizleme anahtarı vardır (FR-48).
 */
export function ProfilePage() {
  const params = useParams<{ userId: string }>();
  const requested = parseUserId(params.userId);
  const me = useMeQuery(true);

  const userId =
    requested === "invalid" ? null : (requested ?? me.data?.id ?? null);
  const profile = useProfileQuery(userId);
  const isOwn = me.data !== undefined && userId === me.data.id;

  if (requested === "invalid") {
    return <Alert severity="error">Kullanıcı bulunamadı.</Alert>;
  }
  if (requested === null && me.isError) {
    return <Alert severity="error">{errorMessage(me.error)}</Alert>;
  }
  if (profile.isError) {
    return (
      <Alert
        severity="error"
        action={
          <Button
            color="inherit"
            size="small"
            onClick={() => void profile.refetch()}
          >
            Tekrar dene
          </Button>
        }
      >
        {errorMessage(profile.error)}
      </Alert>
    );
  }
  if (!profile.data) {
    return (
      <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
        <CircularProgress aria-label="Profil yükleniyor" />
      </Box>
    );
  }

  return <ProfileView profile={profile.data} isOwn={isOwn} />;
}

function ProfileView({ profile, isOwn }: { profile: Profile; isOwn: boolean }) {
  const hideBadges = useHideLocationBadgesMutation(profile.id);

  return (
    <Box sx={{ width: "100%" }}>
      <Stack spacing={0.5} sx={{ mb: 3 }}>
        <Typography
          variant="h4"
          component="h1"
          sx={{ overflowWrap: "anywhere" }}
        >
          {profile.full_name}
        </Typography>
        {isOwn ? (
          <Typography color="text.secondary">Profilim</Typography>
        ) : null}
      </Stack>

      <Stack spacing={3}>
        <Section
          title={`Rozetler (${profile.badges.length})`}
          action={
            isOwn ? (
              <VisibilityChip
                hidden={profile.hide_location_badges}
                disabled={hideBadges.isPending}
                onToggle={(value) => hideBadges.mutate(value)}
              />
            ) : null
          }
        >
          {isOwn && hideBadges.error ? (
            <Alert severity="error" sx={{ mx: 2, mt: 1 }}>
              {errorMessage(hideBadges.error)}
            </Alert>
          ) : null}
          {!isOwn && profile.hide_location_badges ? (
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ px: 2, pt: 1 }}
            >
              Bu kullanıcı lokasyon rozetlerini gizliyor.
            </Typography>
          ) : null}
          {profile.badges.length === 0 ? (
            <Empty>Henüz rozet yok.</Empty>
          ) : (
            <List aria-label="Rozetler">
              {profile.badges.map((badge) => (
                <ListItem key={badgeKey(badge)}>
                  <ListItemText
                    primary={badge.name}
                    secondary={badgeDetail(badge)}
                  />
                </ListItem>
              ))}
            </List>
          )}
        </Section>

        <Section title={`Topluluklar (${profile.communities.length})`}>
          {profile.communities.length === 0 ? (
            <Empty>Henüz bir topluluğa üye değil.</Empty>
          ) : (
            <List aria-label="Topluluklar">
              {profile.communities.map((community) => (
                <ListItem key={community.id} disablePadding>
                  <ListItemButton
                    component={RouterLink}
                    to={`/communities/${community.id}`}
                    sx={{ minHeight: 44 }}
                  >
                    <ListItemText
                      primary={community.name}
                      secondary={community.code}
                    />
                  </ListItemButton>
                </ListItem>
              ))}
            </List>
          )}
        </Section>

        <Section title={`Aktif ilanlar (${profile.active_listings.length})`}>
          {profile.active_listings.length === 0 ? (
            <Empty>Aktif ilan yok.</Empty>
          ) : (
            <List aria-label="Aktif ilanlar">
              {profile.active_listings.map((listing) => (
                <ListItem key={listing.id} disablePadding>
                  <ListItemButton
                    component={RouterLink}
                    to={`/listings/${listing.id}`}
                    sx={{ minHeight: 44, flexWrap: "wrap", gap: 1 }}
                  >
                    <ListItemText
                      primary={listing.title}
                      secondary={`${listing.place} · ${formatListingDateTime(listing.starts_at)}`}
                      sx={{ minWidth: 0 }}
                      slotProps={{
                        primary: { sx: { overflowWrap: "anywhere" } },
                      }}
                    />
                    <Stack direction="row" spacing={1}>
                      <Chip
                        size="small"
                        label={categoryLabel(listing.category)}
                      />
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${listing.participant_count}/${listing.capacity} kişi`}
                      />
                    </Stack>
                  </ListItemButton>
                </ListItem>
              ))}
            </List>
          )}
          <Box sx={{ px: 2, pb: 1.5 }}>
            <Link component={RouterLink} to="/listings">
              Tüm ilanlar
            </Link>
          </Box>
        </Section>
      </Stack>
    </Box>
  );
}

function Section({
  title,
  action,
  children,
}: {
  title: string;
  /** Başlığın sağında küçük bir düğme (ör. rozet görünürlüğü). */
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Paper variant="outlined" component="section" aria-label={title}>
      <Stack
        direction="row"
        spacing={1}
        sx={{
          px: 2,
          pt: 1.5,
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <Typography variant="h6" component="h2">
          {title}
        </Typography>
        {action}
      </Stack>
      {children}
    </Paper>
  );
}

/**
 * Lokasyon rozetlerinin görünürlüğü (#373): göz ikonlu küçük düğme. "Herkese açık" ↔ "Yalnızca
 * sen". Ekran okuyucu için anahtar (switch); açıkken lokasyon rozetleri başkalarından gizlidir.
 */
function VisibilityChip({
  hidden,
  disabled,
  onToggle,
}: {
  hidden: boolean;
  disabled: boolean;
  onToggle: (hidden: boolean) => void;
}) {
  return (
    <Tooltip
      title={
        hidden
          ? "Lokasyon rozetlerinizi yalnızca siz görüyorsunuz."
          : "Profilinize bakan herkes lokasyon rozetlerinizi görebilir."
      }
    >
      <Chip
        role="switch"
        aria-checked={hidden}
        aria-label="Lokasyon rozetlerimi başkalarından gizle"
        icon={
          hidden ? (
            <VisibilityOffOutlined aria-hidden />
          ) : (
            <VisibilityOutlined aria-hidden />
          )
        }
        label={hidden ? "Yalnızca sen" : "Herkese açık"}
        size="small"
        variant="outlined"
        disabled={disabled}
        onClick={() => onToggle(!hidden)}
      />
    </Tooltip>
  );
}

function Empty({ children }: { children: ReactNode }) {
  return (
    <Typography color="text.secondary" sx={{ px: 2, py: 1.5 }}>
      {children}
    </Typography>
  );
}
