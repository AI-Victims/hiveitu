import AddIcon from "@mui/icons-material/Add";
import {
  Alert,
  Button,
  CircularProgress,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";

import {
  uniqueItems,
  useAnnouncementsQuery,
  useCreateAnnouncementMutation,
  useSetPinnedMutation,
  type Announcement,
} from "../api";
import { errorMessage, pinErrorMessage } from "../errors";
import { formatDateTime } from "../format";
import { wrapText } from "../paths";
import { LoadMore } from "./LoadMore";
import { PinButton, PinnedChip } from "./PinControls";

const TITLE_MAX = 200;
const BODY_MAX = 5000;

export function AnnouncementsSection({
  communityId,
  canModerate,
}: {
  communityId: number;
  canModerate: boolean;
}) {
  const announcements = useAnnouncementsQuery(communityId);
  const createAnnouncement = useCreateAnnouncementMutation(communityId);
  const pin = useSetPinnedMutation("announcements", communityId);
  const [formOpen, setFormOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function handlePublish(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextTitle = title.trim();
    const nextBody = body.trim();
    if (!nextTitle || !nextBody) {
      setFormError("Duyuru başlığı ve metni boş olamaz.");
      return;
    }
    setFormError(null);
    setNotice(null);
    try {
      await createAnnouncement.mutateAsync({ title: nextTitle, body: nextBody });
      setTitle("");
      setBody("");
      setFormOpen(false);
      setNotice("Duyuru yayımlandı.");
    } catch (error) {
      setFormError(errorMessage(error, "Duyuru yayımlanamadı."));
    }
  }

  const items: Announcement[] = uniqueItems(announcements.data?.pages);

  return (
    <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }} component="section" aria-labelledby="announcements-title">
      <Stack spacing={2}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "flex-start", sm: "center" }}
          spacing={1}
        >
          <Typography id="announcements-title" variant="h6" component="h2">
            Duyurular
          </Typography>
          {canModerate ? (
            <Button
              variant="outlined"
              size="small"
              startIcon={<AddIcon />}
              onClick={() => {
                setFormOpen((open) => !open);
                setFormError(null);
              }}
            >
              {formOpen ? "Formu kapat" : "Duyuru yayımla"}
            </Button>
          ) : null}
        </Stack>

        {canModerate && formOpen ? (
          <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }}>
            <Stack component="form" spacing={1.5} onSubmit={handlePublish} noValidate>
              {formError ? <Alert severity="error">{formError}</Alert> : null}
              <TextField
                label="Duyuru başlığı"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                slotProps={{ htmlInput: { maxLength: TITLE_MAX } }}
                helperText={`${title.length}/${TITLE_MAX}`}
                disabled={createAnnouncement.isPending}
                fullWidth
                required
              />
              <TextField
                label="Duyuru metni"
                value={body}
                onChange={(event) => setBody(event.target.value)}
                multiline
                minRows={3}
                slotProps={{ htmlInput: { maxLength: BODY_MAX } }}
                helperText={`${body.length}/${BODY_MAX}`}
                disabled={createAnnouncement.isPending}
                fullWidth
                required
              />
              <Button
                type="submit"
                variant="contained"
                disabled={createAnnouncement.isPending}
                sx={{ alignSelf: "flex-start" }}
              >
                {createAnnouncement.isPending ? <CircularProgress size={20} color="inherit" /> : "Yayımla"}
              </Button>
            </Stack>
          </Paper>
        ) : null}
        {notice ? <Alert severity="success">{notice}</Alert> : null}
        {pin.isError ? <Alert severity="error">{pinErrorMessage(pin.error)}</Alert> : null}

        {announcements.isPending ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography color="text.secondary">Duyurular yükleniyor…</Typography>
          </Stack>
        ) : announcements.isError && items.length === 0 ? (
          <Alert
            severity="error"
            action={
              <Button color="inherit" size="small" onClick={() => void announcements.refetch()}>
                Tekrar dene
              </Button>
            }
          >
            {errorMessage(announcements.error, "Duyurular yüklenemedi.")}
          </Alert>
        ) : items.length === 0 ? (
          <Typography color="text.secondary">Bu toplulukta henüz duyuru yok.</Typography>
        ) : (
          <Stack spacing={1.5}>
            {items.map((announcement) => (
              <Paper key={announcement.id} variant="outlined" sx={{ p: 1.5, minWidth: 0, ...wrapText }}>
                <Stack spacing={0.5} alignItems="flex-start">
                  {announcement.is_pinned ? <PinnedChip /> : null}
                  <Typography variant="subtitle1" component="h3" fontWeight={700} sx={wrapText}>
                    {announcement.title}
                  </Typography>
                  <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", ...wrapText }}>
                    {announcement.body}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {announcement.author.full_name} · {formatDateTime(announcement.created_at)}
                  </Typography>
                  {canModerate ? (
                    <PinButton
                      title={announcement.title}
                      isPinned={announcement.is_pinned}
                      disabled={pin.isPending}
                      onClick={() =>
                        pin.mutate({ itemId: announcement.id, pinned: !announcement.is_pinned })
                      }
                    />
                  ) : null}
                </Stack>
              </Paper>
            ))}
          </Stack>
        )}
        {items.length > 0 ? <LoadMore query={announcements} listName="Duyurular" /> : null}
      </Stack>
    </Paper>
  );
}
