import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";

import { createComment, fetchComments, reportContent, type Comment, type CommentPage } from "../api";
import { COMMENT_PAGE_SIZE, mergeComments } from "../comments";
import { errorCode, errorMessage, reportErrorMessage } from "../errors";
import { ReportContentDialog } from "./ReportContentDialog";
import { formatDateTime } from "../format";
import { wrapText } from "../paths";
import { useKeepPosition } from "./useKeepPosition";
import { useThreadScroll } from "./useThreadScroll";

export const THREAD_POLL_INTERVAL_MS = 5000;
const COMMENT_MAX_LENGTH = 5000;

/** Yalnızca ekran okuyucu için; görünmez ve sayfada yer kaplamaz. */
const screenReaderOnly = {
  position: "absolute",
  width: "1px",
  height: "1px",
  overflow: "hidden",
  clipPath: "inset(50%)",
  whiteSpace: "nowrap",
} as const;

export function ThreadComments({
  threadId,
  titleRef,
}: {
  threadId: number;
  /** "Başa git" odağı buraya verir. */
  titleRef?: RefObject<HTMLElement | null>;
}) {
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

  const [hasOlder, setHasOlder] = useState(false);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [olderError, setOlderError] = useState<string | null>(null);
  const [olderLoaded, setOlderLoaded] = useState<{ press: number; count: number } | null>(null);
  /** İlk sayfanın en eski yorumu; daha eskiler canlı bölgenin (`role="log"`) dışında durur. */
  const [logStartId, setLogStartId] = useState<number | null>(null);

  const nextSinceRef = useRef<string | null>(null);
  const pollingInFlightRef = useRef(false);
  const postingRef = useRef(false);
  const pollNowRef = useRef<() => void>(() => {});
  const firstPageLoadedRef = useRef(false);
  /** Yüklenen sayfaların sınırı: sonraki eski sayfanın imleci ve yüklü en eski `id`. */
  const olderRef = useRef<{ cursor: string | null; oldestId: number }>({ cursor: null, oldestId: 0 });
  /** Sayfası henüz yüklenmemiş yorumlardaki değişiklikler; sayfa gelince uygulanır. */
  const heldRef = useRef<Comment[]>([]);
  /** Süren eski sayfa isteği; sıfırlanınca boşalır ve geç gelen yanıt yok sayılır. */
  const olderRequestRef = useRef<symbol | null>(null);
  const focusHeadingRef = useRef(false);

  const sectionRef = useRef<HTMLDivElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const olderButtonRef = useRef<HTMLButtonElement>(null);

  const inputRef = useRef<HTMLTextAreaElement>(null);

  useKeepPosition(sectionRef, comments[0]?.id ?? null);
  const { scrollToBottom, showOwnComment } = useThreadScroll(sectionRef, {
    ready: !loading && loadError === null,
    lastId: comments.at(-1)?.id ?? null,
  });

  function showFirstPage(page: CommentPage) {
    const items = mergeComments([], page.items);
    const cursor = page.next_cursor ?? null;
    firstPageLoadedRef.current = true;
    nextSinceRef.current = page.next_since ?? null;
    olderRef.current = { cursor, oldestId: items[0]?.id ?? 0 };
    setComments(items);
    setLogStartId(items[0]?.id ?? null);
    setHasOlder(cursor !== null);
    setLoadError(null);
  }

  /** Yenilemeden gelenler. Sayfası yüklenmemiş bir yorum listeye tek başına girmez. */
  function receiveChanges(items: Comment[]) {
    const { cursor, oldestId } = olderRef.current;
    const notLoaded = (comment: Comment) => cursor !== null && comment.id < oldestId;
    heldRef.current = mergeComments(heldRef.current, items.filter(notLoaded));
    const visible = items.filter((comment) => !notLoaded(comment));
    if (visible.length > 0) setComments((prev) => mergeComments(prev, visible));
  }

  useEffect(() => {
    let cancelled = false;
    nextSinceRef.current = null;
    pollingInFlightRef.current = false;
    firstPageLoadedRef.current = false;
    olderRef.current = { cursor: null, oldestId: 0 };
    heldRef.current = [];
    olderRequestRef.current = null;
    setHasOlder(false);
    setLoadingOlder(false);
    setOlderError(null);
    setOlderLoaded(null);
    setLogStartId(null);
    setComments([]);
    setLoadError(null);
    setPollError(null);
    setLoading(true);

    void (async () => {
      try {
        const page = await fetchComments(threadId, { limit: COMMENT_PAGE_SIZE });
        if (cancelled) return;
        showFirstPage(page);
      } catch (error) {
        if (cancelled) return;
        setLoadError(errorMessage(error, "Yorumlar yüklenemedi."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
      olderRequestRef.current = null;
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
        if (!firstPageLoadedRef.current) {
          // İlk yükleme başarısız olmuştu: bu istek onun yerine geçer.
          const first = await fetchComments(threadId, { limit: COMMENT_PAGE_SIZE });
          if (cancelled) return;
          setPollError(null);
          showFirstPage(first);
          return;
        }
        const page = await fetchComments(threadId, {
          since: nextSinceRef.current ?? undefined,
          limit: 50,
        });
        if (cancelled) return;
        setPollError(null);
        receiveChanges(page.items);
        // `page.next_cursor` kullanılmaz: `since`'siz yenilemede gelir ve eski sayfa imlecini bozar.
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

    pollNowRef.current = () => void pollOnce();
    startInterval();
    document.addEventListener("visibilitychange", handleVisibilityChange);
    return () => {
      cancelled = true;
      pollNowRef.current = () => {};
      stopInterval();
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [threadId, loading]);

  // Son sayfadan sonra düğme kaybolur; odak sayfanın başına düşmesin.
  useLayoutEffect(() => {
    if (!focusHeadingRef.current) return;
    focusHeadingRef.current = false;
    headingRef.current?.focus({ preventScroll: true });
  }, [hasOlder]);

  async function handleShowOlder() {
    const { cursor } = olderRef.current;
    if (cursor === null || olderRequestRef.current !== null) return;
    const request = Symbol("older");
    olderRequestRef.current = request;
    setLoadingOlder(true);
    setOlderError(null);
    try {
      const page = await fetchComments(threadId, { cursor, limit: COMMENT_PAGE_SIZE });
      if (olderRequestRef.current !== request) return;
      const nextCursor = page.next_cursor ?? null;
      const oldestId = page.items.reduce(
        (oldest, comment) => Math.min(oldest, comment.id),
        olderRef.current.oldestId,
      );
      olderRef.current = { cursor: nextCursor, oldestId };
      const held = heldRef.current;
      heldRef.current = [];
      setComments((prev) => mergeComments(prev, page.items));
      receiveChanges(held);
      focusHeadingRef.current =
        nextCursor === null && document.activeElement === olderButtonRef.current;
      setHasOlder(nextCursor !== null);
      setOlderLoaded((last) => ({ press: (last?.press ?? 0) + 1, count: page.items.length }));
    } catch (error) {
      if (olderRequestRef.current !== request) return;
      setOlderError(errorMessage(error, "Daha eski yorumlar yüklenemedi."));
    } finally {
      if (olderRequestRef.current === request) {
        olderRequestRef.current = null;
        setLoadingOlder(false);
      }
    }
  }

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
      showOwnComment();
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
        // Kaldırma `since` ile gelir; listeyi sıfırlamak yüklenen eski yorumları kapatırdı.
        pollNowRef.current();
        return false;
      }
      setReportError(message);
      return false;
    } finally {
      setReporting(false);
    }
  }

  function goToForm() {
    scrollToBottom();
    inputRef.current?.focus({ preventScroll: true });
  }

  function goToTop() {
    window.scrollTo(0, 0);
    titleRef?.current?.focus({ preventScroll: true });
  }

  const isOlder = (comment: Comment) => logStartId !== null && comment.id < logStartId;
  const olderComments = comments.filter(isOlder);

  const renderComment = (comment: Comment) => (
    <Paper key={comment.id} data-comment-id={comment.id} variant="outlined" sx={{ p: 1.5, minWidth: 0, ...wrapText }}>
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
  );

  return (
    <Paper
      ref={sectionRef}
      variant="outlined"
      sx={{ p: 2, minWidth: 0, position: "relative" }}
      component="section"
      aria-labelledby="comments-title"
    >
      <Stack spacing={2}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "flex-start", sm: "center" }}
          spacing={0.5}
        >
          <Stack direction="row" spacing={2} alignItems="center">
            <Typography
              id="comments-title"
              ref={headingRef}
              tabIndex={-1}
              variant="h6"
              component="h2"
              sx={{ outline: "none" }}
            >
              Yorumlar
            </Typography>
            <Button onClick={goToForm} sx={{ minHeight: 44 }}>
              Yorum yaz
            </Button>
          </Stack>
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

        <Box role="status" sx={screenReaderOnly}>
          {/* `key`: aynı sayı ikinci kez gelse de yeniden okunur. */}
          {olderLoaded ? (
            <span key={olderLoaded.press}>{olderLoaded.count} eski yorum yüklendi.</span>
          ) : null}
        </Box>
        {olderError ? <Alert severity="error">{olderError}</Alert> : null}
        {hasOlder ? (
          // `disabled` değil: yüklenirken klavye odağı düğmede kalsın.
          <Button
            ref={olderButtonRef}
            variant="outlined"
            onClick={() => void handleShowOlder()}
            aria-disabled={loadingOlder}
            sx={{ alignSelf: "center", minHeight: 44 }}
          >
            {loadingOlder ? "Yükleniyor…" : "Daha eski yorumları göster"}
          </Button>
        ) : null}
        {olderComments.length > 0 ? (
          <Stack spacing={1.5} role="group" aria-label="Daha eski yorumlar">
            {olderComments.map(renderComment)}
          </Stack>
        ) : null}

        {loading ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography color="text.secondary">Yorumlar yükleniyor…</Typography>
          </Stack>
        ) : comments.length === 0 ? (
          loadError ? null : (
            <Typography color="text.secondary">
              Henüz yorum yok. İlk yorumu siz yazabilirsiniz.
            </Typography>
          )
        ) : (
          <Stack spacing={1.5} role="log" aria-live="polite" aria-label="Tartışma yorumları">
            {comments.filter((comment) => !isOlder(comment)).map(renderComment)}
          </Stack>
        )}

        <Stack component="form" spacing={1.5} onSubmit={handleSubmit} noValidate>
          <TextField
            label="Yorum yaz"
            value={body}
            onChange={(event) => setBody(event.target.value)}
            inputRef={inputRef}
            multiline
            minRows={2}
            slotProps={{ htmlInput: { maxLength: COMMENT_MAX_LENGTH } }}
            helperText={`${body.length}/${COMMENT_MAX_LENGTH}`}
            disabled={posting}
            fullWidth
          />
          {postError ? <Alert severity="error">{postError}</Alert> : null}
          <Stack direction="row" spacing={2} justifyContent="space-between">
            <Button onClick={goToTop} sx={{ minHeight: 44 }}>
              Başa git
            </Button>
            <Button type="submit" variant="contained" disabled={posting || body.trim() === ""}>
              {posting ? <CircularProgress size={20} color="inherit" /> : "Yorumu gönder"}
            </Button>
          </Stack>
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
