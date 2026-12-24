import { Button, List, ListItem, ListItemButton, ListItemText, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { CourseCodeBadge } from "../../../components/CourseCodeBadge";
import { EmptyState } from "../../../components/EmptyState";
import { useMyCommunities } from "../api";
import { CourseSearch } from "../components/CourseSearch";
import { retryPages } from "../errors";
import { LoadMore, Loading, RetryAlert, useIsEmbed, useSlidesBase, wrapText } from "../components/common";

const MY_COURSES_ID = "slides-my-courses";

export function CommunitiesPage() {
  const base = useSlidesBase();
  const coursesPath = useIsEmbed() ? "/embed/courses" : "/courses";
  const communities = useMyCommunities();
  const items = communities.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2, minWidth: 0 }}>
      <Typography variant="h5" component="h1">
        Slayt Asistanı
      </Typography>
      <Typography color="text.secondary">
        Bir ders seçin, dokümanlarından birini açın ve slaytlara dayanan cevaplar alın.
      </Typography>
      <CourseSearch />

      {communities.isPending ? (
        <Loading />
      ) : communities.isError && items.length === 0 ? (
        <RetryAlert error={communities.error} onRetry={() => void communities.refetch()} />
      ) : items.length === 0 ? (
        <EmptyState
          illustration="slides"
          title="Henüz bir ders topluluğuna üye değilsiniz"
          description="Bir dersin topluluğuna katıldığınızda o dersin dokümanları burada listelenir."
          action={
            <Button component={RouterLink} to={coursesPath} variant="contained">
              Derslere göz at
            </Button>
          }
        />
      ) : (
        <Stack spacing={1} component="section" aria-labelledby={MY_COURSES_ID}>
          <Typography id={MY_COURSES_ID} variant="h6" component="h2">
            Derslerim
          </Typography>
          <List disablePadding aria-labelledby={MY_COURSES_ID}>
            {items.map((community) =>
              community.course_id === null ? (
                <ListItem key={community.id} divider sx={{ gap: 3 }}>
                  <CourseCodeBadge code={community.code} />
                  <ListItemText
                    primary={community.name}
                    secondary={`${community.code} · Bu topluluk bir derse bağlı olmadığı için dokümanı yok.`}
                    sx={wrapText}
                  />
                </ListItem>
              ) : (
                <ListItemButton
                  key={community.id}
                  divider
                  component={RouterLink}
                  to={`${base}/courses/${community.course_id}`}
                  sx={{ gap: 3 }}
                >
                  <CourseCodeBadge code={community.code} />
                  <ListItemText primary={community.name} secondary={community.code} sx={wrapText} />
                </ListItemButton>
              ),
            )}
          </List>
        </Stack>
      )}

      {communities.isError && items.length > 0 && (
        <RetryAlert
          error={communities.error}
          onRetry={() => void retryPages(communities)}
        />
      )}
      {communities.hasNextPage && !communities.isError && (
        <LoadMore loading={communities.isFetchingNextPage} onClick={() => void communities.fetchNextPage()} />
      )}
    </Stack>
  );
}
