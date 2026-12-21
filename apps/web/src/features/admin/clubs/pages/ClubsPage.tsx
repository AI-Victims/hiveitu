import { Alert, Button, CircularProgress, Paper, Stack, TextField, Typography } from "@mui/material";
import { type FormEvent, useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { AdminOnly, ForbiddenNotice, pageSx, wrapText } from "../../common/AdminOnly";
import { errorMessage, isForbidden } from "../../common/errors";
import { type Club, useClubs, useCreateClub } from "../api";

const NAME_MAX = 120;

/** Sunucu da adı böyle düzeltir; mesaj ve istek aynı metni kullansın. */
const normalize = (value: string) => value.split(/\s+/).filter(Boolean).join(" ");

function CreateClubForm() {
  const create = useCreateClub();
  const [name, setName] = useState("");
  const [created, setCreated] = useState<string | null>(null);
  const value = normalize(name);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!value || create.isPending) return;
    setCreated(null);
    create.mutate(value, {
      onSuccess: (club) => {
        setCreated(club.name);
        setName("");
      },
    });
  }

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Stack component="form" spacing={2} onSubmit={submit} noValidate sx={{ minWidth: 0 }}>
        <Typography variant="subtitle1" component="h2">
          Yeni kulüp
        </Typography>
        <TextField
          label="Kulüp adı"
          value={name}
          onChange={(event) => setName(event.target.value)}
          slotProps={{ htmlInput: { maxLength: NAME_MAX } }}
          fullWidth
        />
        <Button
          type="submit"
          variant="contained"
          disabled={!value || create.isPending}
          sx={{ alignSelf: "flex-start", minHeight: 44 }}
        >
          Kulüp oluştur
        </Button>
        {created && <Alert severity="success">“{created}” kulübü oluşturuldu.</Alert>}
        {create.isError && <Alert severity="error">{errorMessage(create.error)}</Alert>}
      </Stack>
    </Paper>
  );
}

function ClubRow({ club }: { club: Club }) {
  return (
    <Paper component="li" variant="outlined" aria-label={club.name} sx={{ p: 2 }}>
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
        <Typography variant="subtitle1" component="h3" sx={{ ...wrapText, flex: "1 1 12rem", minWidth: 0 }}>
          {club.name}
        </Typography>
        <Button
          component={RouterLink}
          to={`/admin/clubs/${club.id}`}
          state={{ clubName: club.name }}
          variant="outlined"
          sx={{ minHeight: 44 }}
        >
          Temsilciler
        </Button>
      </Stack>
    </Paper>
  );
}

function ClubsContent() {
  const clubs = useClubs();
  const items = clubs.data?.pages.flatMap((p) => p.items) ?? [];

  if (isForbidden(clubs.error)) return <ForbiddenNotice />;

  return (
    <Stack spacing={2} sx={pageSx}>
      <Typography variant="h5" component="h1">
        Kulüpler
      </Typography>
      <CreateClubForm />
      {clubs.isPending && <CircularProgress aria-label="Yükleniyor" />}
      {clubs.isError && <Alert severity="error">{errorMessage(clubs.error)}</Alert>}
      {clubs.isSuccess && items.length === 0 && <Typography color="text.secondary">Henüz kulüp yok.</Typography>}
      <Stack component="ul" aria-label="Kulüpler" spacing={1.5} sx={{ listStyle: "none", p: 0, m: 0 }}>
        {items.map((club) => (
          <ClubRow key={club.id} club={club} />
        ))}
      </Stack>
      {clubs.hasNextPage && (
        <Button
          variant="outlined"
          onClick={() => void clubs.fetchNextPage()}
          disabled={clubs.isFetchingNextPage}
          sx={{ alignSelf: "center", minHeight: 44 }}
        >
          Daha fazla yükle
        </Button>
      )}
    </Stack>
  );
}

export function ClubsPage() {
  return (
    <AdminOnly>
      <ClubsContent />
    </AdminOnly>
  );
}
