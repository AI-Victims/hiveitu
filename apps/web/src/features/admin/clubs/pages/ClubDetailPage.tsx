import { Alert, Box, Button, CircularProgress, Divider, Paper, Stack, Typography } from "@mui/material";
import { type InfiniteData, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link as RouterLink, useLocation, useParams } from "react-router-dom";

import { AdminOnly, ForbiddenNotice, pageSx, wrapText } from "../../common/AdminOnly";
import { AdminApiError, errorMessage, isForbidden } from "../../common/errors";
import { type AdminUser, type Club, clubsKeys, useRepresentatives } from "../api";
import { AssignRepresentative } from "../components/AssignRepresentative";
import { RevokeDialog } from "../components/RevokeDialog";

const NOT_FOUND = new AdminApiError(404, "CLUB_NOT_FOUND");

function parseClubId(raw: string | undefined): number | null {
  if (!raw || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

/** Ad listeden gelen bağlantının `state`'inden ya da kulüp listesi önbelleğinden okunur. */
function useClubName(clubId: number): string {
  const location = useLocation();
  const queryClient = useQueryClient();
  const fromState = (location.state as { clubName?: unknown } | null)?.clubName;
  if (typeof fromState === "string") return fromState;
  const cached = queryClient
    .getQueryData<InfiniteData<{ items: Club[] }>>(clubsKeys.list())
    ?.pages.flatMap((p) => p.items)
    .find((club) => club.id === clubId);
  return cached?.name ?? `Kulüp #${clubId}`;
}

function NotFound({ error }: { error: unknown }) {
  return (
    <Stack spacing={2} sx={pageSx}>
      <Alert severity="error">{errorMessage(error)}</Alert>
      <Button component={RouterLink} to="/admin/clubs" variant="outlined" sx={{ alignSelf: "flex-start" }}>
        Kulüplere dön
      </Button>
    </Stack>
  );
}

function RepresentativeRow({ user, onRevoke }: { user: AdminUser; onRevoke: () => void }) {
  return (
    <Paper component="li" variant="outlined" aria-label={user.full_name} sx={{ p: 1.5 }}>
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
        <Box sx={{ flex: "1 1 12rem", minWidth: 0 }}>
          <Typography variant="body1" sx={wrapText}>
            {user.full_name}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={wrapText}>
            {user.email}
          </Typography>
        </Box>
        <Button color="error" variant="outlined" onClick={onRevoke} sx={{ minHeight: 44 }}>
          Temsilciliği geri al
        </Button>
      </Stack>
    </Paper>
  );
}

function ClubDetail({ clubId }: { clubId: number }) {
  const clubName = useClubName(clubId);
  const reps = useRepresentatives(clubId);
  const [revoking, setRevoking] = useState<AdminUser | null>(null);
  const items = reps.data?.pages.flatMap((p) => p.items) ?? [];

  if (isForbidden(reps.error)) return <ForbiddenNotice />;
  if (reps.error instanceof AdminApiError && reps.error.status === 404) return <NotFound error={reps.error} />;

  return (
    <Stack spacing={2} sx={pageSx}>
      <Button component={RouterLink} to="/admin/clubs" sx={{ alignSelf: "flex-start" }}>
        ← Kulüpler
      </Button>
      <Typography variant="h5" component="h1" sx={wrapText}>
        {clubName}
      </Typography>
      <Typography variant="h6" component="h2">
        Temsilciler
      </Typography>
      {reps.isPending && <CircularProgress aria-label="Yükleniyor" />}
      {reps.isError && <Alert severity="error">{errorMessage(reps.error)}</Alert>}
      {reps.isSuccess && items.length === 0 && (
        <Typography color="text.secondary">Bu kulübün henüz temsilcisi yok.</Typography>
      )}
      {items.length > 0 && (
        <Stack component="ul" aria-label="Temsilciler" spacing={1} sx={{ listStyle: "none", p: 0, m: 0 }}>
          {items.map((user) => (
            <RepresentativeRow key={user.id} user={user} onRevoke={() => setRevoking(user)} />
          ))}
        </Stack>
      )}
      {reps.hasNextPage && (
        <Button
          variant="outlined"
          onClick={() => void reps.fetchNextPage()}
          disabled={reps.isFetchingNextPage}
          sx={{ alignSelf: "center", minHeight: 44 }}
        >
          Daha fazla yükle
        </Button>
      )}
      <Divider />
      <AssignRepresentative clubId={clubId} representativeIds={new Set(items.map((u) => u.id))} />
      {revoking && (
        <RevokeDialog clubId={clubId} clubName={clubName} user={revoking} onClose={() => setRevoking(null)} />
      )}
    </Stack>
  );
}

export function ClubDetailPage() {
  const clubId = parseClubId(useParams().clubId);
  return (
    <AdminOnly>{clubId === null ? <NotFound error={NOT_FOUND} /> : <ClubDetail clubId={clubId} />}</AdminOnly>
  );
}
