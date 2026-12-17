import AddIcon from "@mui/icons-material/Add";
import { Alert, Button, List, ListItem, ListItemButton, ListItemText, Snackbar, Stack, Typography } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import { type SlideDocument, useCourseCommunity, useCourseDocuments } from "../api";
import { DocumentFormDialog } from "../components/DocumentFormDialog";
import { JoinPrompt } from "../components/JoinPrompt";
import {
  BackLink,
  LoadMore,
  Loading,
  RetryAlert,
  parseId,
  useIsEmbed,
  useSlidesBase,
  wrapText,
} from "../components/common";
import { RemoveDocumentDialog } from "../components/RemoveDocumentDialog";
import { isNotMember } from "../errors";

type Dialog = { kind: "add" } | { kind: "replace" | "remove"; document: SlideDocument } | null;

export function DocumentsPage() {
  const courseId = parseId(useParams().courseId);
  const base = useSlidesBase();
  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2, minWidth: 0 }}>
      <BackLink to={base} label="Derslerim" />
      {courseId === null ? <Alert severity="warning">Ders bulunamadı.</Alert> : <CourseDocuments courseId={courseId} />}
    </Stack>
  );
}

function CourseDocuments({ courseId }: { courseId: number }) {
  const base = useSlidesBase();
  const community = useCourseCommunity(courseId);
  const documents = useCourseDocuments(courseId);
  const items = documents.data?.pages.flatMap((page) => page.items) ?? [];
  const title = community.data ? `${community.data.code} · ${community.data.name}` : "Ders dokümanları";
  // Yönetim yalnızca web'de ve yalnızca sunucu `can_moderate` dediyse; asıl yetki kontrolü sunucuda.
  const canManage = !useIsEmbed() && community.data?.can_moderate === true;
  const [dialog, setDialog] = useState<Dialog>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const done = (message: string) => {
    setDialog(null);
    setNotice(message);
  };

  // Hata veriden önce bakılır: önbellekte eski liste olsa bile üye olmayana gösterilmez.
  const body = isNotMember(documents.error) ? (
    <JoinPrompt courseId={courseId} />
  ) : documents.isPending ? (
    <Loading />
  ) : documents.isError && items.length === 0 ? (
    <RetryAlert error={documents.error} onRetry={() => void documents.refetch()} />
  ) : (
    <>
      {items.length === 0 ? (
        <Alert severity="info">Bu derse henüz doküman eklenmemiş.</Alert>
      ) : (
        <List disablePadding>
          {items.map((document) => (
            <ListItem key={document.id} divider disablePadding sx={{ flexDirection: "column", alignItems: "stretch" }}>
              <ListItemButton component={RouterLink} to={`${base}/courses/${courseId}/documents/${document.id}`}>
                <ListItemText primary={document.title} secondary={`${document.page_count} sayfa`} sx={wrapText} />
              </ListItemButton>
              {canManage && (
                <Stack direction="row" spacing={1} sx={{ px: 1, pb: 1 }}>
                  <Button aria-label={`Değiştir: ${document.title}`} onClick={() => setDialog({ kind: "replace", document })}>
                    Değiştir
                  </Button>
                  <Button color="error" aria-label={`Kaldır: ${document.title}`} onClick={() => setDialog({ kind: "remove", document })}>
                    Kaldır
                  </Button>
                </Stack>
              )}
            </ListItem>
          ))}
        </List>
      )}
      {documents.isError && (
        <RetryAlert
          error={documents.error}
          onRetry={() => void (documents.isFetchNextPageError ? documents.fetchNextPage() : documents.refetch())}
        />
      )}
      {documents.hasNextPage && !documents.isError && (
        <LoadMore loading={documents.isFetchingNextPage} onClick={() => void documents.fetchNextPage()} />
      )}
    </>
  );

  return (
    <>
      <Typography variant="h5" component="h1" sx={wrapText}>
        {title}
      </Typography>
      {canManage && !isNotMember(documents.error) && (
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => setDialog({ kind: "add" })} sx={{ alignSelf: "flex-start" }}>
          Doküman ekle
        </Button>
      )}
      {body}
      {dialog?.kind === "add" && <DocumentFormDialog courseId={courseId} onClose={() => setDialog(null)} onDone={done} />}
      {dialog?.kind === "replace" && (
        <DocumentFormDialog courseId={courseId} document={dialog.document} onClose={() => setDialog(null)} onDone={done} />
      )}
      {dialog?.kind === "remove" && (
        <RemoveDocumentDialog courseId={courseId} document={dialog.document} onClose={() => setDialog(null)} onDone={done} />
      )}
      <Snackbar open={notice !== null} autoHideDuration={4000} onClose={() => setNotice(null)} message={notice} />
    </>
  );
}
