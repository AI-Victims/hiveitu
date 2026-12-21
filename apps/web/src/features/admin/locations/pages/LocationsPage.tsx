import { Alert, Box, Button, Chip, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import { useState } from "react";

import { AdminOnly, ForbiddenNotice, pageSx, wrapText } from "../../common/AdminOnly";
import { errorMessage, isForbidden } from "../../common/errors";
import { useLocations } from "../api";
import { LocationDialog } from "../components/LocationDialog";
import { RemoveLocationDialog } from "../components/RemoveLocationDialog";
import { CATEGORY_LABELS, type Location } from "../validation";

type DialogState = { kind: "create" } | { kind: "edit" | "remove"; location: Location } | null;

const coordinates = (l: Location) => `${l.latitude.toFixed(5)}, ${l.longitude.toFixed(5)}`;

function LocationRow({ location, onEdit, onRemove }: { location: Location; onEdit: () => void; onRemove: () => void }) {
  return (
    <Paper component="li" variant="outlined" aria-label={location.name} sx={{ p: 2 }}>
      <Stack spacing={1}>
        <Box>
          <Typography variant="subtitle1" component="h2" sx={wrapText}>
            {location.name}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={wrapText}>
            {location.code}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
          <Chip size="small" variant="outlined" label={CATEGORY_LABELS[location.category]} />
          <Typography variant="body2">Yarıçap: {location.checkin_radius_m} m</Typography>
          <Typography variant="body2" color="text.secondary" sx={wrapText}>
            {coordinates(location)}
          </Typography>
        </Stack>
        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap" }}>
          <Button variant="outlined" onClick={onEdit} sx={{ minHeight: 44 }}>
            Düzenle
          </Button>
          <Button variant="outlined" color="error" onClick={onRemove} sx={{ minHeight: 44 }}>
            Kaldır
          </Button>
        </Stack>
      </Stack>
    </Paper>
  );
}

function LocationsContent() {
  const locations = useLocations();
  const [dialog, setDialog] = useState<DialogState>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const items = locations.data?.pages.flatMap((p) => p.items) ?? [];

  if (isForbidden(locations.error)) return <ForbiddenNotice />;

  const open = (next: DialogState) => {
    setNotice(null);
    setDialog(next);
  };
  const done = (message: string) => {
    setDialog(null);
    setNotice(message);
  };

  return (
    <Stack spacing={2} sx={pageSx}>
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
        <Typography variant="h5" component="h1" sx={{ flex: "1 1 auto" }}>
          Kampüs noktaları
        </Typography>
        <Button variant="contained" onClick={() => open({ kind: "create" })} sx={{ minHeight: 44 }}>
          Nokta ekle
        </Button>
      </Stack>
      {notice && <Alert severity="success">{notice}</Alert>}
      {locations.isPending && <CircularProgress aria-label="Yükleniyor" />}
      {locations.isError && <Alert severity="error">{errorMessage(locations.error)}</Alert>}
      {locations.isSuccess && items.length === 0 && (
        <Typography color="text.secondary">Henüz kampüs noktası yok.</Typography>
      )}
      {items.length > 0 && (
        <Stack component="ul" aria-label="Kampüs noktaları" spacing={1.5} sx={{ listStyle: "none", p: 0, m: 0 }}>
          {items.map((location) => (
            <LocationRow
              key={location.id}
              location={location}
              onEdit={() => open({ kind: "edit", location })}
              onRemove={() => open({ kind: "remove", location })}
            />
          ))}
        </Stack>
      )}
      {locations.hasNextPage && (
        <Button
          variant="outlined"
          onClick={() => void locations.fetchNextPage()}
          disabled={locations.isFetchingNextPage}
          sx={{ alignSelf: "center", minHeight: 44 }}
        >
          Daha fazla yükle
        </Button>
      )}
      {dialog?.kind === "create" && <LocationDialog onClose={() => setDialog(null)} onSaved={done} />}
      {dialog?.kind === "edit" && (
        <LocationDialog location={dialog.location} onClose={() => setDialog(null)} onSaved={done} />
      )}
      {dialog?.kind === "remove" && (
        <RemoveLocationDialog location={dialog.location} onClose={() => setDialog(null)} onRemoved={done} />
      )}
    </Stack>
  );
}

export function LocationsPage() {
  return (
    <AdminOnly>
      <LocationsContent />
    </AdminOnly>
  );
}
