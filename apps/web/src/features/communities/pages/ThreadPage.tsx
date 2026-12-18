import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import { Alert, Button, CircularProgress, Paper, Stack, Typography } from "@mui/material";
import { Link as RouterLink, useParams } from "react-router-dom";

import { useThreadQuery } from "../api";
import { ThreadComments } from "../components/ThreadComments";
import { errorMessage, isNotMember } from "../errors";
import { formatDateTime } from "../format";
import { communityPath, parseId, useEmbedPrefix, wrapText } from "../paths";

export function ThreadPage() {
  const params = useParams();
  const prefix = useEmbedPrefix();
  const communityId = parseId(params.communityId);
  const threadId = parseId(params.threadId);
  const threadQuery = useThreadQuery(threadId);

  if (communityId === null || threadId === null) {
    return <Alert severity="warning">Tartışma bağlantısı geçersiz.</Alert>;
  }

  return (
    <Stack spacing={2} sx={{ maxWidth: 900, mx: "auto", width: "100%", minWidth: 0, py: 2 }}>
      <Button
        component={RouterLink}
        to={communityPath(prefix, communityId)}
        startIcon={<ArrowBackIcon />}
        sx={{ alignSelf: "flex-start" }}
      >
        Topluluğa dön
      </Button>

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
              <Typography variant="h5" component="h1" fontWeight={700} sx={wrapText}>
                {threadQuery.data.title}
              </Typography>
              <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", ...wrapText }}>
                {threadQuery.data.body}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {threadQuery.data.author.full_name} · {formatDateTime(threadQuery.data.created_at)}
              </Typography>
            </Stack>
          </Paper>
          <ThreadComments threadId={threadQuery.data.id} />
        </>
      )}
    </Stack>
  );
}
