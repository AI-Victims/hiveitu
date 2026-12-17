import { Alert, List, ListItemButton, ListItemText, Stack, Typography } from "@mui/material";
import { Link as RouterLink, useParams } from "react-router-dom";

import { useCourseCommunity, useCourseDocuments } from "../api";
import { JoinPrompt } from "../components/JoinPrompt";
import {
  BackLink,
  LoadMore,
  Loading,
  RetryAlert,
  parseId,
  useSlidesBase,
  wrapText,
} from "../components/common";
import { isNotMember } from "../errors";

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
            <ListItemButton
              key={document.id}
              divider
              component={RouterLink}
              to={`${base}/courses/${courseId}/documents/${document.id}`}
            >
              <ListItemText primary={document.title} secondary={`${document.page_count} sayfa`} sx={wrapText} />
            </ListItemButton>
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
      {body}
    </>
  );
}
