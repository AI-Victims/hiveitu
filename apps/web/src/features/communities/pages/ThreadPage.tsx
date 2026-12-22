import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import { Alert, Button, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import { useRef, useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import { reportContent, useThreadQuery } from "../api";
import { ReportContentDialog } from "../components/ReportContentDialog";
import { ThreadComments } from "../components/ThreadComments";
import { errorCode, errorMessage, isNotMember, reportErrorMessage } from "../errors";
import { formatDateTime } from "../format";
import { communityPath, parseId, useEmbedPrefix, wrapText } from "../paths";

export function ThreadPage() {
  const params = useParams();
  const prefix = useEmbedPrefix();
  const communityId = parseId(params.communityId);
  const threadId = parseId(params.threadId);
  const threadQuery = useThreadQuery(threadId);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const [reportOpen, setReportOpen] = useState(false);
  const [reportError, setReportError] = useState("");
  const [reporting, setReporting] = useState(false);
  const [reported, setReported] = useState(false);
  const [reportNotice, setReportNotice] = useState<{ severity: "success" | "error"; text: string } | null>(null);

  async function submitThreadReport(reason: string): Promise<boolean> {
    if (threadId === null) return false;
    setReportError("");
    setReporting(true);
    try {
      await reportContent("thread", threadId, reason);
      setReportOpen(false);
      setReported(true);
      setReportNotice({ severity: "success", text: "Bildirim moderasyon kuyruğuna iletildi." });
      return true;
    } catch (error) {
      const message = reportErrorMessage(error);
      if (errorCode(error) === "ITEM_REMOVED") {
        setReportOpen(false);
        setReportError("");
        setReportNotice({ severity: "error", text: message });
        void threadQuery.refetch();
        return false;
      }
      setReportError(message);
      return false;
    } finally {
      setReporting(false);
    }
  }

  if (communityId === null || threadId === null) {
    return <Alert severity="warning">Tartışma bağlantısı geçersiz.</Alert>;
  }

  return (
    // Yorumlarda okunan yeri `useKeepPosition` korur; tarayıcı ayrıca düzeltmesin.
    <Stack
      spacing={2}
      sx={{
        width: "100%",
        minWidth: 0,
        pt: 2,
        // Telefonda, sayfa en alttayken kabuğun "+" düğmesi "Yorumu gönder"i örtmesin.
        pb: prefix === "" ? { xs: 14, md: 2 } : 2,
        overflowAnchor: "none",
      }}
    >
      <Button
        component={RouterLink}
        to={communityPath(prefix, communityId)}
        startIcon={<ArrowBackIcon />}
        sx={{ alignSelf: "flex-start" }}
      >
        Topluluğa dön
      </Button>

      {reportNotice ? <Alert severity={reportNotice.severity}>{reportNotice.text}</Alert> : null}

      {threadQuery.isPending ? (
        <Stack direction="row" spacing={1} alignItems="center">
          <CircularProgress size={22} />
          <Typography color="text.secondary">Başlık yükleniyor…</Typography>
        </Stack>
      ) : !threadQuery.data ? (
        <Alert
          severity={isNotMember(threadQuery.error) ? "info" : "error"}
          action={
            isNotMember(threadQuery.error) ? null : (
              <Button color="inherit" size="small" onClick={() => void threadQuery.refetch()}>
                Tekrar dene
              </Button>
            )
          }
        >
          {errorMessage(threadQuery.error, "Başlık yüklenemedi.")}
        </Alert>
      ) : threadQuery.data.is_removed ? (
        <Paper variant="outlined" sx={{ p: 2 }}>
          <Alert severity="info">
            Bu başlık bir moderatör tarafından kaldırıldı. Yorumlar gizlendi.
          </Alert>
        </Paper>
      ) : (
        <>
          {threadQuery.isError ? (
            <Alert
              severity="warning"
              action={
                <Button color="inherit" size="small" onClick={() => void threadQuery.refetch()}>
                  Tekrar dene
                </Button>
              }
            >
              Başlık yenilenemedi; son başarılı yükleme gösteriliyor.
            </Alert>
          ) : null}
          <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }}>
            <Stack spacing={1}>
              <Typography
                ref={titleRef}
                tabIndex={-1}
                variant="h5"
                component="h1"
                fontWeight={700}
                sx={{ outline: "none", ...wrapText }}
              >
                {threadQuery.data.title}
              </Typography>
              <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", ...wrapText }}>
                {threadQuery.data.body}
              </Typography>
              <Stack
                direction="row"
                spacing={1}
                useFlexGap
                sx={{ flexWrap: "wrap", alignItems: "center", justifyContent: "space-between" }}
              >
                <Typography variant="caption" color="text.secondary">
                  {threadQuery.data.author.full_name} · {formatDateTime(threadQuery.data.created_at)}
                </Typography>
                <Button
                  size="small"
                  variant="outlined"
                  color="error"
                  disabled={reported || reporting}
                  onClick={() => {
                    setReportError("");
                    setReportNotice(null);
                    setReportOpen(true);
                  }}
                >
                  {reported ? "Bildirildi" : "Bildir"}
                </Button>
              </Stack>
            </Stack>
          </Paper>
          <ThreadComments key={threadQuery.data.id} threadId={threadQuery.data.id} titleRef={titleRef} />
          {reportOpen ? (
            <ReportContentDialog
              open
              kind="thread"
              targetText={threadQuery.data.title ?? ""}
              submitting={reporting}
              serverError={reportError}
              onClose={() => {
                if (!reporting) {
                  setReportOpen(false);
                  setReportError("");
                }
              }}
              onSubmit={submitThreadReport}
            />
          ) : null}
        </>
      )}
    </Stack>
  );
}
