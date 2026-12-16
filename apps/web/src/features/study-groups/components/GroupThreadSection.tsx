import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Divider,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useRef, useState } from "react";

import { api } from "../../../app/api";
import {
  type StudyGroupMessage,
  type StudyGroupsApi,
  listMessages,
  postMessage,
} from "../api";
import { getErrorMessage, isNotGroupMember } from "../errors";
import { formatDateTime, mergeMessages } from "../messages";

export const THREAD_POLL_INTERVAL_MS = 5000;
const MESSAGE_MAX_LENGTH = 5000;

interface GroupThreadSectionProps {
  groupId: number;
  client?: StudyGroupsApi;
  onAccessRevoked: () => void;
}

export function GroupThreadSection({
  groupId,
  client = api,
  onAccessRevoked,
}: GroupThreadSectionProps) {
  const [messages, setMessages] = useState<StudyGroupMessage[]>([]);
  const [olderCursor, setOlderCursor] = useState<string | null>(null);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [bodyInput, setBodyInput] = useState("");
  const [postError, setPostError] = useState<string | null>(null);
  const [isPosting, setIsPosting] = useState(false);
  const [accessRevoked, setAccessRevoked] = useState(false);

  const nextSinceRef = useRef<string | null>(null);
  const pollingInFlightRef = useRef(false);
  const accessRevokedRef = useRef(false);
  const onAccessRevokedRef = useRef(onAccessRevoked);
  onAccessRevokedRef.current = onAccessRevoked;

  useEffect(() => {
    let cancelled = false;
    nextSinceRef.current = null;
    pollingInFlightRef.current = false;
    accessRevokedRef.current = false;
    setAccessRevoked(false);
    setMessages([]);
    setOlderCursor(null);
    setLoadError(null);
    setLoadingInitial(true);

    void (async () => {
      try {
        const page = await listMessages(client, groupId, { limit: 30 });
        if (cancelled) return;
        setMessages(page.items);
        setOlderCursor(page.next_cursor ?? null);
        nextSinceRef.current = page.next_since ?? null;
      } catch (err) {
        if (cancelled) return;
        if (isNotGroupMember(err)) {
          accessRevokedRef.current = true;
          setAccessRevoked(true);
          onAccessRevokedRef.current();
          return;
        }
        setLoadError(getErrorMessage(err, "Mesajlar yüklenemedi."));
      } finally {
        if (!cancelled) {
          setLoadingInitial(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [groupId, client]);

  useEffect(() => {
    if (loadingInitial || accessRevoked) return;

    let cancelled = false;
    let intervalId: number | null = null;

    function stopInterval() {
      if (intervalId !== null) {
        window.clearInterval(intervalId);
        intervalId = null;
      }
    }

    async function pollOnce() {
      if (
        cancelled ||
        accessRevokedRef.current ||
        pollingInFlightRef.current ||
        document.visibilityState !== "visible"
      ) {
        return;
      }
      pollingInFlightRef.current = true;
      try {
        const page = await listMessages(client, groupId, {
          since: nextSinceRef.current ?? undefined,
          limit: 50,
        });
        if (cancelled) return;
        if (page.items.length > 0) {
          setMessages((prev) => mergeMessages(prev, page.items));
        }
        if (page.next_since !== undefined && page.next_since !== null) {
          nextSinceRef.current = page.next_since;
        }
      } catch (err) {
        if (cancelled) return;
        if (isNotGroupMember(err)) {
          accessRevokedRef.current = true;
          setAccessRevoked(true);
          stopInterval();
          onAccessRevokedRef.current();
        }
      } finally {
        pollingInFlightRef.current = false;
      }
    }

    function startInterval() {
      if (
        cancelled ||
        accessRevokedRef.current ||
        intervalId !== null ||
        document.visibilityState !== "visible"
      ) {
        return;
      }
      intervalId = window.setInterval(() => {
        void pollOnce();
      }, THREAD_POLL_INTERVAL_MS);
    }

    function handleVisibilityChange() {
      if (document.visibilityState === "visible") {
        void pollOnce();
        startInterval();
      } else {
        stopInterval();
      }
    }

    startInterval();
    document.addEventListener("visibilitychange", handleVisibilityChange);

    return () => {
      cancelled = true;
      stopInterval();
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [groupId, client, loadingInitial, accessRevoked]);

  async function handleLoadOlder() {
    if (!olderCursor || loadingOlder || accessRevokedRef.current) return;
    setLoadingOlder(true);
    setLoadError(null);
    try {
      const page = await listMessages(client, groupId, {
        cursor: olderCursor,
        limit: 30,
      });
      setMessages((prev) => mergeMessages(prev, page.items));
      setOlderCursor(page.next_cursor ?? null);
    } catch (err) {
      if (isNotGroupMember(err)) {
        accessRevokedRef.current = true;
        setAccessRevoked(true);
        onAccessRevokedRef.current();
        return;
      }
      setLoadError(getErrorMessage(err, "Daha eski mesajlar yüklenemedi."));
    } finally {
      setLoadingOlder(false);
    }
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = bodyInput.trim();
    if (!trimmed || isPosting || accessRevokedRef.current) return;
    setIsPosting(true);
    setPostError(null);
    try {
      const created = await postMessage(client, groupId, trimmed);
      setMessages((prev) => mergeMessages(prev, [created]));
      setBodyInput("");
    } catch (err) {
      if (isNotGroupMember(err)) {
        accessRevokedRef.current = true;
        setAccessRevoked(true);
        onAccessRevokedRef.current();
        return;
      }
      setPostError(getErrorMessage(err, "Mesaj gönderilemedi."));
    } finally {
      setIsPosting(false);
    }
  }

  return (
    <Paper variant="outlined" sx={{ p: 2 }} data-testid="group-thread-section">
      <Stack spacing={2}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "flex-start", sm: "center" }}
          spacing={0.5}
        >
          <Typography variant="h6" component="h2">
            Grup Başlığı
          </Typography>
          <Typography variant="caption" color="text.secondary">
            5 saniyede bir otomatik yenilenir
          </Typography>
        </Stack>

        {loadError ? <Alert severity="error">{loadError}</Alert> : null}

        {olderCursor ? (
          <Button
            variant="outlined"
            size="small"
            onClick={() => void handleLoadOlder()}
            disabled={loadingOlder}
            sx={{ alignSelf: "flex-start" }}
          >
            {loadingOlder ? "Yükleniyor…" : "Daha eski mesajları yükle"}
          </Button>
        ) : null}

        {loadingInitial ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography variant="body2" color="text.secondary">
              Mesajlar yükleniyor…
            </Typography>
          </Stack>
        ) : messages.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            Henüz mesaj yok. İlk mesajı siz yazın.
          </Typography>
        ) : (
          <Stack divider={<Divider flexItem />} spacing={1.5}>
            {messages.map((message) => (
              <Box key={message.id} data-testid={`group-message-${message.id}`}>
                <Stack
                  direction="row"
                  justifyContent="space-between"
                  alignItems="baseline"
                  spacing={1}
                  flexWrap="wrap"
                  useFlexGap
                >
                  <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                    {message.author.full_name}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    {formatDateTime(message.created_at)}
                  </Typography>
                </Stack>
                {message.is_removed ? (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ fontStyle: "italic", mt: 0.5 }}
                  >
                    Bu mesaj bir moderatör tarafından kaldırıldı.
                  </Typography>
                ) : (
                  <Typography
                    variant="body2"
                    sx={{
                      whiteSpace: "pre-wrap",
                      overflowWrap: "anywhere",
                      mt: 0.5,
                    }}
                  >
                    {message.body ?? ""}
                  </Typography>
                )}
              </Box>
            ))}
          </Stack>
        )}

        <Divider />

        <Stack component="form" spacing={1.5} onSubmit={handleSubmit} noValidate>
          {postError ? <Alert severity="error">{postError}</Alert> : null}
          <TextField
            label="Mesajınız"
            value={bodyInput}
            onChange={(event) => setBodyInput(event.target.value)}
            inputProps={{ maxLength: MESSAGE_MAX_LENGTH }}
            multiline
            minRows={2}
            fullWidth
            disabled={isPosting}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={isPosting || bodyInput.trim().length === 0}
            sx={{ alignSelf: { xs: "stretch", sm: "flex-end" } }}
          >
            {isPosting ? "Gönderiliyor…" : "Gönder"}
          </Button>
        </Stack>
      </Stack>
    </Paper>
  );
}
