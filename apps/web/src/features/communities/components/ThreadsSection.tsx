import { Alert, Box, Button, CircularProgress, List, ListItem, ListItemButton, ListItemText, Paper, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";

import { uniqueItems, useCreateThreadMutation, useSetPinnedMutation, useThreadsQuery } from "../api";
import { errorMessage, pinErrorMessage } from "../errors";
import { formatDateTime } from "../format";
import { threadPath, wrapText } from "../paths";
import { LoadMore } from "./LoadMore";
import { PinButton, PinnedChip } from "./PinControls";

const TITLE_MAX = 200;
const BODY_MAX = 5000;

export function ThreadsSection({
  communityId,
  prefix,
  canModerate,
}: {
  communityId: number;
  prefix: string;
  canModerate: boolean;
}) {
  const threads = useThreadsQuery(communityId, true);
  const createThread = useCreateThreadMutation(communityId);
  const pin = useSetPinnedMutation("threads", communityId);
  const navigate = useNavigate();
  const [formOpen, setFormOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextTitle = title.trim();
    const nextBody = body.trim();
    if (!nextTitle || !nextBody) {
      setFormError("Başlık ve başlangıç metni boş olamaz.");
      return;
    }
    setFormError(null);
    try {
      const created = await createThread.mutateAsync({ title: nextTitle, body: nextBody });
      setTitle("");
      setBody("");
      setFormOpen(false);
      void navigate(threadPath(prefix, communityId, created.id));
    } catch (error) {
      setFormError(errorMessage(error, "Tartışma başlığı açılamadı."));
    }
  }

  const items = uniqueItems(threads.data?.pages);

  return (
    <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }} component="section" aria-labelledby="threads-title">
      <Stack spacing={2}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "flex-start", sm: "center" }}
          spacing={1}
        >
          <Typography id="threads-title" variant="h6" component="h2">
            Tartışma Başlıkları
          </Typography>
          <Button variant="outlined" size="small" onClick={() => setFormOpen((open) => !open)}>
            {formOpen ? "Formu kapat" : "Yeni başlık"}
          </Button>
        </Stack>

        {formOpen ? (
          <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }}>
            <Stack component="form" spacing={1.5} onSubmit={handleSubmit} noValidate>
              {formError ? <Alert severity="error">{formError}</Alert> : null}
              <TextField
                label="Başlık"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                slotProps={{ htmlInput: { maxLength: TITLE_MAX } }}
                helperText={`${title.length}/${TITLE_MAX}`}
                disabled={createThread.isPending}
                fullWidth
                required
              />
              <TextField
                label="Başlangıç metni"
                value={body}
                onChange={(event) => setBody(event.target.value)}
                multiline
                minRows={3}
                slotProps={{ htmlInput: { maxLength: BODY_MAX } }}
                helperText={`${body.length}/${BODY_MAX}`}
                disabled={createThread.isPending}
                fullWidth
                required
              />
              <Button type="submit" variant="contained" disabled={createThread.isPending} sx={{ alignSelf: "flex-start" }}>
                {createThread.isPending ? <CircularProgress size={20} color="inherit" /> : "Başlığı aç"}
              </Button>
            </Stack>
          </Paper>
        ) : null}

        {pin.isError ? <Alert severity="error">{pinErrorMessage(pin.error)}</Alert> : null}

        {threads.isPending ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography color="text.secondary">Başlıklar yükleniyor…</Typography>
          </Stack>
        ) : threads.isError && items.length === 0 ? (
          <Alert
            severity="error"
            action={
              <Button color="inherit" size="small" onClick={() => void threads.refetch()}>
                Tekrar dene
              </Button>
            }
          >
            {errorMessage(threads.error, "Başlıklar yüklenemedi.")}
          </Alert>
        ) : items.length === 0 ? (
          <Typography color="text.secondary">Henüz tartışma başlığı yok. İlk başlığı siz açabilirsiniz.</Typography>
        ) : (
          <List disablePadding>
            {items.map((thread) =>
              thread.is_removed ? (
                <ListItem key={thread.id} divider>
                  <ListItemText
                    primary="Bu başlık bir moderatör tarafından kaldırıldı."
                    secondary={`Son etkinlik: ${formatDateTime(thread.last_activity_at)}`}
                    sx={wrapText}
                  />
                </ListItem>
              ) : (
                <ListItem
                  key={thread.id}
                  divider
                  disablePadding
                  sx={{
                    flexDirection: { xs: "column", sm: "row" },
                    alignItems: { xs: "flex-start", sm: "center" },
                  }}
                >
                  <ListItemButton
                    component={RouterLink}
                    to={threadPath(prefix, communityId, thread.id)}
                    sx={{ minWidth: 0, width: "100%" }}
                  >
                    <ListItemText
                      primary={
                        <>
                          {thread.title ?? "Başlık"} {thread.is_pinned ? <PinnedChip /> : null}
                        </>
                      }
                      secondary={`${thread.author.full_name} · ${thread.comment_count} yorum · Son etkinlik: ${formatDateTime(thread.last_activity_at)}`}
                      sx={wrapText}
                    />
                  </ListItemButton>
                  {canModerate ? (
                    <Box sx={{ mx: 1, flexShrink: 0 }}>
                      <PinButton
                        title={thread.title ?? "Başlık"}
                        isPinned={thread.is_pinned}
                        disabled={pin.isPending}
                        onClick={() => pin.mutate({ itemId: thread.id, pinned: !thread.is_pinned })}
                      />
                    </Box>
                  ) : null}
                </ListItem>
              ),
            )}
          </List>
        )}
        {items.length > 0 ? <LoadMore query={threads} listName="Tartışma Başlıkları" /> : null}
      </Stack>
    </Paper>
  );
}
