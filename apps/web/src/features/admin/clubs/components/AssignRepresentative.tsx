import { Alert, Box, Button, Chip, CircularProgress, Paper, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";

import { wrapText } from "../../common/AdminOnly";
import { errorMessage } from "../../common/errors";
import { useDebounced } from "../../common/useDebounced";
import { type AdminUser, useAssignRepresentative, useUserSearch } from "../api";

interface Props {
  clubId: number;
  /** Yüklü temsilci sayfalarındaki kullanıcılar: tekrar atama önerilmez. */
  representativeIds: ReadonlySet<number>;
}

function Candidate({
  user,
  isRepresentative,
  pending,
  onAssign,
}: {
  user: AdminUser;
  isRepresentative: boolean;
  pending: boolean;
  onAssign: () => void;
}) {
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
        {isRepresentative ? (
          <Chip size="small" color="success" label="Zaten temsilci" />
        ) : (
          <>
            {!user.email_verified && <Chip size="small" color="warning" label="E-posta doğrulanmamış" />}
            <Button
              variant="outlined"
              onClick={onAssign}
              disabled={pending || !user.email_verified}
              sx={{ minHeight: 44 }}
            >
              Temsilci yap
            </Button>
          </>
        )}
      </Stack>
    </Paper>
  );
}

export function AssignRepresentative({ clubId, representativeIds }: Props) {
  const [search, setSearch] = useState("");
  const q = useDebounced(search.trim());
  const results = useUserSearch(q);
  const assign = useAssignRepresentative();
  const [assigned, setAssigned] = useState<string | null>(null);
  const items = results.data?.pages.flatMap((p) => p.items) ?? [];

  function onAssign(user: AdminUser) {
    setAssigned(null);
    assign.mutate({ clubId, userId: user.id }, { onSuccess: () => setAssigned(user.full_name) });
  }

  return (
    <Stack spacing={1.5} sx={{ minWidth: 0 }}>
      <Typography variant="h6" component="h2">
        Temsilci ekle
      </Typography>
      <TextField
        type="search"
        label="Temsilci eklemek için e-posta veya ad ara"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        slotProps={{ htmlInput: { maxLength: 100 } }}
        fullWidth
      />
      {assigned && <Alert severity="success">{assigned} temsilci olarak atandı.</Alert>}
      {assign.isError && <Alert severity="error">{errorMessage(assign.error)}</Alert>}
      {q !== "" && results.isPending && <CircularProgress aria-label="Aranıyor" />}
      {results.isError && <Alert severity="error">{errorMessage(results.error)}</Alert>}
      {results.isSuccess && items.length === 0 && (
        <Typography color="text.secondary">Kullanıcı bulunamadı.</Typography>
      )}
      {q !== "" && items.length > 0 && (
        <Stack component="ul" aria-label="Arama sonuçları" spacing={1} sx={{ listStyle: "none", p: 0, m: 0 }}>
          {items.map((user) => (
            <Candidate
              key={user.id}
              user={user}
              isRepresentative={representativeIds.has(user.id)}
              pending={assign.isPending}
              onAssign={() => onAssign(user)}
            />
          ))}
        </Stack>
      )}
      {q !== "" && results.hasNextPage && (
        <Button
          variant="text"
          onClick={() => void results.fetchNextPage()}
          disabled={results.isFetchingNextPage}
          sx={{ alignSelf: "center", minHeight: 44 }}
        >
          Daha fazla sonuç
        </Button>
      )}
    </Stack>
  );
}
