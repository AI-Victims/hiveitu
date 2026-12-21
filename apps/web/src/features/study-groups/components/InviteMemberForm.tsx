import {
  Alert,
  Autocomplete,
  Box,
  Button,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useId, useState } from "react";

import {
  COMMUNITY_MEMBER_SEARCH_LIMIT,
  COMMUNITY_MEMBER_SEARCH_MIN_LENGTH,
  type CommunityMember,
  type StudyGroupsApi,
  useCommunityMemberSearch,
} from "../api";
import { getErrorMessage } from "../errors";
import { useDebounced } from "../useDebounced";

interface InviteMemberFormProps {
  client?: StudyGroupsApi;
  communityId: number;
  ownerId: number;
  /** Yüklü üye sayfalarındaki kullanıcılar; yüklenmemiş üyeyi backend `ALREADY_MEMBER` ile reddeder. */
  memberIds: ReadonlySet<number>;
  onInvite: (userId: number) => Promise<boolean | void>;
  isInviting: boolean;
  feedback?: { severity: "success" | "error"; message: string } | null;
}

export function InviteMemberForm({
  client,
  communityId,
  ownerId,
  memberIds,
  onInvite,
  isInviting,
  feedback,
}: InviteMemberFormProps) {
  const hintId = useId();
  const [open, setOpen] = useState(false);
  const [inputValue, setInputValue] = useState("");
  const [selected, setSelected] = useState<CommunityMember | null>(null);
  // Sahibin gönderdiği bekleyen davetleri listeleyen uç yok: yalnızca bu sayfada gönderilenler bilinir.
  const [invitedIds, setInvitedIds] = useState<ReadonlySet<number>>(
    () => new Set(),
  );

  // Seçilen kişinin adı kutuya yazılınca arama yapılmaz.
  const term = selected ? "" : inputValue.trim().replace(/\s+/g, " ");
  const debouncedTerm = useDebounced(term);
  const canSearch = term.length >= COMMUNITY_MEMBER_SEARCH_MIN_LENGTH;
  const isSettled = canSearch && term === debouncedTerm;
  const search = useCommunityMemberSearch(
    communityId,
    isSettled ? term : "",
    client,
  );
  const options = search.data?.items ?? [];
  const hasMore = Boolean(search.data?.next_cursor);

  function unavailableReason(person: CommunityMember): string | null {
    if (person.id === ownerId) return "Siz";
    if (memberIds.has(person.id)) return "Zaten üye";
    if (invitedIds.has(person.id)) return "Davet edildi";
    return null;
  }

  const canInvite =
    selected !== null && unavailableReason(selected) === null && !isInviting;

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !canInvite) return;
    const ok = await onInvite(selected.id);
    if (ok === false) return;
    setInvitedIds((prev) => new Set(prev).add(selected.id));
    setSelected(null);
    setInputValue("");
  }

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Stack component="form" spacing={1.5} onSubmit={handleSubmit} noValidate>
        <Typography variant="h6" component="h2">
          Üye Davet Et
        </Typography>
        {feedback ? (
          <Alert severity={feedback.severity}>{feedback.message}</Alert>
        ) : null}
        {/* Kutunun üstünde: altta olsaydı açılan liste metni kapatırdı. */}
        <Typography
          id={hintId}
          role="status"
          variant="body2"
          color="text.secondary"
        >
          {hasMore
            ? `İlk ${COMMUNITY_MEMBER_SEARCH_LIMIT} sonuç gösteriliyor. Adı daha ayrıntılı yazın.`
            : `En az ${COMMUNITY_MEMBER_SEARCH_MIN_LENGTH} harf yazın.`}
        </Typography>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          spacing={1.5}
          alignItems={{ xs: "stretch", sm: "flex-start" }}
        >
          <Autocomplete
            fullWidth
            options={options}
            value={selected}
            inputValue={inputValue}
            open={open && canSearch && !search.isError}
            onOpen={() => setOpen(true)}
            onClose={() => setOpen(false)}
            onChange={(_, person) => {
              setSelected(person);
              setInputValue(person?.full_name ?? "");
            }}
            onInputChange={(_, text, reason) => {
              // Diğer nedenler (`reset`, `clear`) seçim değişince gelir; metin `onChange`'de ayarlanır.
              if (reason !== "input") return;
              setSelected(null);
              setInputValue(text);
            }}
            // Eşleştirmeyi sunucu yapar (`ı`/`i` dahil); burada yeniden süzülmez.
            filterOptions={(items) => items}
            getOptionLabel={(person) => person.full_name}
            getOptionKey={(person) => person.id}
            isOptionEqualToValue={(a, b) => a.id === b.id}
            getOptionDisabled={(person) => unavailableReason(person) !== null}
            clearOnBlur={false}
            disabled={isInviting}
            loading={!isSettled || search.isPending}
            loadingText="Üyeler aranıyor…"
            noOptionsText="Bu adla bir topluluk üyesi bulunamadı."
            clearText="Temizle"
            forcePopupIcon={false}
            // Temizle düğmesi için 44 px dokunma hedefi; metin düğmenin altına girmez.
            sx={{
              "& .MuiAutocomplete-clearIndicator": {
                width: 44,
                height: 44,
              },
              "&& .MuiOutlinedInput-root": { pr: 13 },
              "& .MuiAutocomplete-endAdornment": {
                transform: "translateY(-50%)",
                top: "50%",
              },
            }}
            renderOption={({ key, ...props }, person) => {
              const reason = unavailableReason(person);
              return (
                <li key={key} {...props}>
                  <Box sx={{ minWidth: 0, overflowWrap: "anywhere" }}>
                    <Typography variant="body1">{person.full_name}</Typography>
                    {reason ? (
                      <Typography variant="body2" color="text.secondary">
                        {reason}
                      </Typography>
                    ) : null}
                  </Box>
                </li>
              );
            }}
            renderInput={(params) => (
              <TextField
                {...params}
                label="Topluluk üyesi ara"
                slotProps={{
                  htmlInput: {
                    ...params.inputProps,
                    maxLength: 100,
                    "aria-describedby": hintId,
                  },
                }}
              />
            )}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={!canInvite}
            sx={{ flexShrink: 0 }}
          >
            {isInviting ? "Gönderiliyor…" : "Davet et"}
          </Button>
        </Stack>
        {search.isError ? (
          <Alert severity="error">
            {getErrorMessage(search.error, "Üyeler aranamadı.")}
          </Alert>
        ) : null}
      </Stack>
    </Paper>
  );
}
