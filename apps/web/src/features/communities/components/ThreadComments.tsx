import {
  Alert,
  Button,
  CircularProgress,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useRef, useState } from "react";

import { createComment, fetchComments, reportContent, type Comment } from "../api";
import { errorCode, errorMessage, reportErrorMessage } from "../errors";
import { ReportContentDialog } from "./ReportContentDialog";
import { formatDateTime } from "../format";
import { wrapText } from "../paths";

export const THREAD_POLL_INTERVAL_MS = 5000;
const COMMENT_MAX_LENGTH = 5000;

function mergeComments(current: Comment[], incoming: Comment[]): Comment[] {
  const byId = new Map<number, Comment>();
  for (const comment of current) byId.set(comment.id, comment);
  for (const comment of incoming) byId.set(comment.id, comment);
  return [...byId.values()].sort((a, b) => {
    const time = new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
    return time !== 0 ? time : a.id - b.id;
  });
}

export function ThreadComments({ threadId }: { threadId: number }) {
  const [comments, setComments] = useState<Comment[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [body, setBody] = useState("");
  const [postError, setPostError] = useState<string | null>(null);
  const [posting, setPosting] = useState(false);
  const [reportTarget, setReportTarget] = useState<Comment | null>(null);
  const [reportError, setReportError] = useState("");
  const [reporting, setReporting] = useState(false);
  const [reportedIds, setReportedIds] = useState<Set<number>>(() => new Set());
  const [reportNotice, setReportNotice] = useState<{ severity: "success" | "error"; text: string } | null>(null);

  const nextSinceRef = useRef<string | null>(null);
  const pollingInFlightRef = useRef(false);
  const postingRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    nextSinceRef.current = null;
    pollingInFlightRef.current = false;
    setComments([]);
    setLoadError(null);
    setPollError(null);
    setLoading(true);

    void (async () => {
      try {
        const page = await fetchComments(threadId, { limit: 30 });
        if (cancelled) return;
        setComments(mergeComments([], page.items));
        nextSinceRef.current = page.next_since ?? null;
      } catch (error) {
        if (cancelled) return;
        setLoadError(errorMessage(error, "Yorumlar yüklenemedi."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [threadId, reloadKey]);

  useEffect(() => {
    if (loading) return;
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
        pollingInFlightRef.current ||
        document.visibilityState !== "visible"
      ) {
        return;
      }
      pollingInFlightRef.current = true;
      try {
        const page = await fetchComments(threadId, {
          since: nextSinceRef.current ?? undefined,
          limit: 50,
        });
        if (cancelled) return;
        setPollError(null);
        if (page.items.length > 0) {
          setComments((prev) => mergeComments(prev, page.items));
        }
        if (page.next_since !== undefined && page.next_since !== null) {
          nextSinceRef.current = page.next_since;
        }
      } catch (error) {
        if (!cancelled) {
          setPollError(errorMessage(error, "Yorumlar yenilenemedi."));
        }
      } finally {
        pollingInFlightRef.current = false;
      }
    }

    function startInterval() {
      if (
        cancelled ||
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
  }, [threadId, loading]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = body.trim();
    if (!trimmed || postingRef.current) return;
    postingRef.current = true;
    setPosting(true);
    setPostError(null);
    try {
      const created = await createComment(threadId, trimmed);
      setComments((prev) => mergeComments(prev, [created]));
      setBody("");
    } catch (error) {
      setPostError(errorMessage(error, "Yorum gönderilemedi."));
    } finally {
      postingRef.current = false;
      setPosting(false);
    }
  }

  async function submitCommentReport(reason: string): Promise<boolean> {
    if (!reportTarget) return false;
    const target = reportTarget;
    setReportError("");
    setReporting(true);
    try {
      await reportContent("comment", target.id, reason);
      setReportTarget(null);
      setReportedIds((current) => new Set(current).add(target.id));
      setReportNotice({ severity: "success", text: "Bildirim moderasyon kuyruğuna iletildi." });
      return true;
    } catch (error) {
      const message = reportErrorMessage(error);
      if (errorCode(error) === "ITEM_REMOVED") {
        setReportTarget(null);
        setReportError("");
        setReportNotice({ severity: "error", text: message });
        setReloadKey((key) => key + 1);
        return false;
      }
      setReportError(message);
      return false;
    } finally {
      setReporting(false);
    }
  }

  return (
    <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }} component="section" aria-labelledby="comments-title">
      <Stack spacing={2}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "flex-start", sm: "center" }}
          spacing={0.5}
        >
          <Typography id="comments-title" variant="h6" component="h2">
            Yorumlar
          </Typography>
          <Typography variant="caption" color="text.secondary">
            5 saniyede bir otomatik yenilenir
          </Typography>
        </Stack>

        {loadError ? (
          <Alert
            severity="error"
            action={
              <Button color="inherit" size="small" onClick={() => setReloadKey((key) => key + 1)}>
                Tekrar dene
              </Button>
            }
          >
            {loadError}
          </Alert>
        ) : null}
        {pollError ? <Alert severity="error">{pollError}</Alert> : null}
        {reportNotice ? <Alert severity={reportNotice.severity}>{reportNotice.text}</Alert> : null}

        {loading ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography color="text.secondary">Yorumlar yükleniyor…</Typography>
          </Stack>
        ) : comments.length === 0 ? (
          <Typography color="text.secondary">Henüz yorum yok. İlk yorumu sen yazabilirsin.</Typography>
        ) : (
          <Stack spacing={1.5} role="log" aria-live="polite" aria-label="Tartışma yorumları">
            {comments.map((comment) => (
              <Paper key={comment.id} variant="outlined" sx={{ p: 1.5, minWidth: 0, ...wrapText }}>
                {comment.is_removed ? (
                  <Typography variant="body2" color="text.secondary" fontStyle="italic">
                    Bu yorum bir moderatör tarafından kaldırıldı.
                  </Typography>
                ) : (
                  <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", ...wrapText }}>
                    {comment.body}
                  </Typography>
                )}
                <Stack
                  direction="row"
                  spacing={1}
                  useFlexGap
                  sx={{ flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", mt: 0.5 }}
                >
                  <Typography variant="caption" color="text.secondary">
                    {comment.author.full_name} · {formatDateTime(comment.created_at)}
                  </Typography>
                  {!comment.is_removed ? (
                    <Button
                      size="small"
                      variant="outlined"
                      color="error"
                      disabled={reporting || reportedIds.has(comment.id)}
                      onClick={() => {
                        setReportError("");
                        setReportNotice(null);
                        setReportTarget(comment);
                      }}
                      aria-label={
                        reportedIds.has(comment.id)
                          ? `Bildirildi: ${comment.author.full_name} — ${(comment.body ?? "").slice(0, 40)}`
                          : `Yorumu bildir: ${comment.author.full_name} — ${(comment.body ?? "").slice(0, 40)}`
                      }
                    >
                      {reportedIds.has(comment.id) ? "Bildirildi" : "Bildir"}
                    </Button>
                  ) : null}
                </Stack>
              </Paper>
            ))}
          </Stack>
        )}

        <Stack component="form" spacing={1.5} onSubmit={handleSubmit} noValidate>
          <TextField
            label="Yorum yaz"
            value={body}
            onChange={(event) => setBody(event.target.value)}
            multiline
            minRows={2}
            slotProps={{ htmlInput: { maxLength: COMMENT_MAX_LENGTH } }}
            helperText={`${body.length}/${COMMENT_MAX_LENGTH}`}
            disabled={posting}
            fullWidth
          />
          {postError ? <Alert severity="error">{postError}</Alert> : null}
          <Button
            type="submit"
            variant="contained"
            disabled={posting || body.trim() === ""}
            sx={{ alignSelf: "flex-end" }}
          >
            {posting ? <CircularProgress size={20} color="inherit" /> : "Yorumu gönder"}
          </Button>
        </Stack>
      </Stack>
      {reportTarget ? (
        <ReportContentDialog
          open
          kind="comment"
          targetText={reportTarget.body ?? ""}
          submitting={reporting}
          serverError={reportError}
          onClose={() => {
            if (!reporting) {
              setReportTarget(null);
              setReportError("");
            }
          }}
          onSubmit={submitCommentReport}
        />
      ) : null}
    </Paper>
  );
}
