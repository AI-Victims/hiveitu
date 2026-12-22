import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";

import { type CommunityMember, useIsAdmin, useMembersQuery } from "../api";
import { errorMessage } from "../errors";
import { wrapText } from "../paths";
import { useDebounced } from "../useDebounced";
import { ModeratorDialog } from "./ModeratorDialog";

const SEARCH_MAX = 100;
/** Dokunma hedefi (apps/web/AGENTS.md, embed modu). */
const TOUCH_TARGET = { minHeight: 44 } as const;

/** Topluluğun üyeleri (#407). Başta kapalıdır: açılmadan istek atmaz, dar ekranda tek satırdır. */
export function MembersSection({
  communityId,
  canModerate,
}: {
  communityId: number;
  canModerate: boolean;
}) {
  const [open, setOpen] = useState(false);

  return (
    <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }} component="section" aria-labelledby="members-title">
      <Stack spacing={2}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}>
          <Typography id="members-title" variant="h6" component="h2">
            Üyeler
          </Typography>
          <Button
            variant="outlined"
            size="small"
            aria-expanded={open}
            onClick={() => setOpen((current) => !current)}
            sx={TOUCH_TARGET}
          >
            {open ? "Üyeleri gizle" : "Üyeleri göster"}
          </Button>
        </Stack>
        {open ? <MemberList communityId={communityId} canModerate={canModerate} /> : null}
      </Stack>
    </Paper>
  );
}

function MemberList({ communityId, canModerate }: { communityId: number; canModerate: boolean }) {
  // `can_moderate` moderatörde de doğrudur; atama düğmeleri yalnızca yöneticinindir.
  const isAdmin = useIsAdmin(canModerate);
  const [search, setSearch] = useState("");
  const q = useDebounced(search.trim().replace(/\s+/g, " "));
  const members = useMembersQuery(communityId, q);
  const [selected, setSelected] = useState<CommunityMember | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const items = members.data?.pages.flatMap((page) => page.items) ?? [];

  function select(member: CommunityMember) {
    setNotice(null);
    setSelected(member);
  }

  return (
    <Stack spacing={1.5} sx={{ minWidth: 0 }}>
      <TextField
        type="search"
        label="Ada göre ara"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        slotProps={{ htmlInput: { maxLength: SEARCH_MAX } }}
        fullWidth
      />
      {notice ? (
        <Alert severity="success" sx={wrapText}>
          {notice}
        </Alert>
      ) : null}
      {members.isPending ? <CircularProgress size={20} aria-label="Üyeler yükleniyor" /> : null}
      {members.isError ? (
        <Alert
          severity="error"
          action={
            <Button
              color="inherit"
              size="small"
              onClick={() =>
                void (members.isFetchNextPageError ? members.fetchNextPage() : members.refetch())
              }
            >
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(members.error, "Üyeler yüklenemedi.")}
        </Alert>
      ) : null}
      {members.isSuccess && !members.isPlaceholderData && items.length === 0 ? (
        <Typography color="text.secondary">
          {q ? "Bu adla bir üye bulunamadı." : "Bu toplulukta henüz üye yok."}
        </Typography>
      ) : null}
      {items.length > 0 ? (
        <Stack component="ul" spacing={1} sx={{ listStyle: "none", p: 0, m: 0 }}>
          {items.map((member) => (
            <MemberRow
              key={member.id}
              member={member}
              onSelect={isAdmin ? () => select(member) : undefined}
            />
          ))}
        </Stack>
      ) : null}
      {members.hasNextPage ? (
        <Button
          variant="outlined"
          onClick={() => void members.fetchNextPage()}
          disabled={members.isFetchingNextPage || members.isPlaceholderData}
          sx={{ alignSelf: "center", ...TOUCH_TARGET }}
        >
          Daha fazla yükle
        </Button>
      ) : null}
      {selected ? (
        <ModeratorDialog
          communityId={communityId}
          member={selected}
          onClose={() => setSelected(null)}
          onDone={(message) => {
            setSelected(null);
            setNotice(message);
          }}
        />
      ) : null}
    </Stack>
  );
}

function MemberRow({ member, onSelect }: { member: CommunityMember; onSelect?: () => void }) {
  const action = member.is_moderator ? "Moderatörlükten çıkar" : "Moderatör yap";
  return (
    <Stack
      component="li"
      direction={{ xs: "column", sm: "row" }}
      spacing={1}
      justifyContent="space-between"
      alignItems={{ xs: "flex-start", sm: "center" }}
      sx={{ minWidth: 0, pb: 1, borderBottom: 1, borderColor: "divider" }}
    >
      <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap" alignItems="center" sx={{ minWidth: 0 }}>
        <Typography sx={{ minWidth: 0, ...wrapText }}>{member.full_name}</Typography>
        {member.is_moderator ? <Chip size="small" color="secondary" label="Moderatör" /> : null}
      </Stack>
      {onSelect ? (
        <Button
          size="small"
          variant="outlined"
          color={member.is_moderator ? "error" : "primary"}
          aria-label={`${action}: ${member.full_name}`}
          onClick={onSelect}
          sx={{ flexShrink: 0, ...TOUCH_TARGET }}
        >
          {action}
        </Button>
      ) : null}
    </Stack>
  );
}
