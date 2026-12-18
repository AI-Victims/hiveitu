import { Alert, Button, CircularProgress, Stack, TextField, Typography } from "@mui/material";
import { useEffect, useState } from "react";

import { type AdminUser, isAdmin, useMe, useUsers } from "../api";
import { EditRolesDialog } from "../components/EditRolesDialog";
import { StatusDialog } from "../components/StatusDialog";
import { UserRow } from "../components/UserRow";
import { FORBIDDEN_MESSAGE, errorMessage, isForbidden } from "../errors";

const SEARCH_DELAY_MS = 300;

function useDebounced(value: string): string {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [value]);
  return debounced;
}

type Dialog = { kind: "roles" | "status"; userId: number } | null;

export function UsersPage() {
  const me = useMe();
  const admin = isAdmin(me.data);
  const [search, setSearch] = useState("");
  const q = useDebounced(search.trim());
  const users = useUsers(q, admin);
  const [dialog, setDialog] = useState<Dialog>(null);

  const items: AdminUser[] = users.data?.pages.flatMap((p) => p.items) ?? [];
  // Diyalog, önbellekteki güncel kaydı gösterir (başarılı işlemden sonra satır yenilenir).
  const dialogUser = dialog ? items.find((item) => item.id === dialog.userId) : undefined;

  if (me.isPending) {
    return (
      <Stack sx={{ maxWidth: "md", mx: "auto", py: 2 }}>
        <CircularProgress aria-label="Yükleniyor" />
      </Stack>
    );
  }
  if (me.isError) {
    return <Alert severity="error">{errorMessage(me.error)}</Alert>;
  }
  if (!admin || isForbidden(users.error)) {
    return (
      <Stack sx={{ maxWidth: "md", mx: "auto", py: 2 }}>
        <Alert severity="warning">{FORBIDDEN_MESSAGE}</Alert>
      </Stack>
    );
  }

  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2, minWidth: 0 }}>
      <Typography variant="h5" component="h1">
        Kullanıcılar
      </Typography>
      <TextField
        type="search"
        label="E-posta veya ad ara"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        slotProps={{ htmlInput: { maxLength: 100 } }}
        fullWidth
      />
      {users.isPending && <CircularProgress aria-label="Yükleniyor" />}
      {users.isError && <Alert severity="error">{errorMessage(users.error)}</Alert>}
      {users.isSuccess && items.length === 0 && (
        <Typography color="text.secondary">Kullanıcı bulunamadı.</Typography>
      )}
      <Stack component="ul" spacing={1.5} sx={{ listStyle: "none", p: 0, m: 0 }}>
        {items.map((user) => (
          <UserRow
            key={user.id}
            user={user}
            isSelf={user.id === me.data?.id}
            onEditRoles={() => setDialog({ kind: "roles", userId: user.id })}
            onChangeStatus={() => setDialog({ kind: "status", userId: user.id })}
          />
        ))}
      </Stack>
      {users.hasNextPage && (
        <Button
          variant="outlined"
          onClick={() => void users.fetchNextPage()}
          disabled={users.isFetchingNextPage}
          sx={{ alignSelf: "center" }}
        >
          Daha fazla yükle
        </Button>
      )}
      {dialog?.kind === "roles" && dialogUser && (
        <EditRolesDialog
          user={dialogUser}
          isSelf={dialogUser.id === me.data?.id}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog?.kind === "status" && dialogUser && (
        <StatusDialog user={dialogUser} onClose={() => setDialog(null)} />
      )}
    </Stack>
  );
}
