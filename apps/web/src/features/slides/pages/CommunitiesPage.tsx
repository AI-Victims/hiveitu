import { Alert, List, ListItem, ListItemButton, ListItemText, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { useMyCommunities } from "../api";
import { CourseSearch } from "../components/CourseSearch";
import { LoadMore, Loading, RetryAlert, useSlidesBase, wrapText } from "../components/common";

export function CommunitiesPage() {
  const base = useSlidesBase();
  const communities = useMyCommunities();
  const items = communities.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <Stack spacing={2} sx={{ maxWidth: "md", mx: "auto", py: 2, minWidth: 0 }}>
      <Typography variant="h5" component="h1">
        Slayt Asistanı
      </Typography>
      <Typography color="text.secondary">
        Bir ders seç, dokümanlarından birini aç ve slaytlara dayanan cevaplar al.
      </Typography>

      {communities.isPending ? (
        <Loading />
      ) : communities.isError && items.length === 0 ? (
        <RetryAlert error={communities.error} onRetry={() => void communities.refetch()} />
      ) : items.length === 0 ? (
        <Alert severity="info" sx={wrapText}>
          Henüz bir ders topluluğuna üye değilsin. Bir dersin topluluğuna katıldığında o dersin
          dokümanları burada listelenir.
        </Alert>
      ) : (
        <List disablePadding>
          {items.map((community) =>
            community.course_id === null ? (
              <ListItem key={community.id} divider>
                <ListItemText
                  primary={community.code}
                  secondary={`${community.name} · Bu topluluk bir derse bağlı olmadığı için dokümanı yok.`}
                  sx={wrapText}
                />
              </ListItem>
            ) : (
              <ListItemButton
                key={community.id}
                divider
                component={RouterLink}
                to={`${base}/courses/${community.course_id}`}
              >
                <ListItemText primary={community.code} secondary={community.name} sx={wrapText} />
              </ListItemButton>
            ),
          )}
        </List>
      )}

      {communities.isError && items.length > 0 && (
        <RetryAlert
          error={communities.error}
          onRetry={() =>
            void (communities.isFetchNextPageError ? communities.fetchNextPage() : communities.refetch())
          }
        />
      )}
      {communities.hasNextPage && !communities.isError && (
        <LoadMore loading={communities.isFetchingNextPage} onClick={() => void communities.fetchNextPage()} />
      )}
      <CourseSearch />
    </Stack>
  );
}
