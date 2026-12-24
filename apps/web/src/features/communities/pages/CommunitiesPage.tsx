import {
  Alert,
  Button,
  CircularProgress,
  List,
  ListItemButton,
  ListItemText,
  Stack,
  Typography,
} from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { CourseCodeBadge } from "../../../components/CourseCodeBadge";
import { EmptyState } from "../../../components/EmptyState";
import { useMyCommunitiesQuery } from "../api";
import { errorMessage } from "../errors";
import { communityPath, useEmbedPrefix, wrapText } from "../paths";

export function CommunitiesPage() {
  const prefix = useEmbedPrefix();
  const communities = useMyCommunitiesQuery();
  const items = communities.data?.items ?? [];

  return (
    <Stack spacing={2} sx={{ width: "100%", minWidth: 0, py: 2 }}>
      <Typography variant="h5" component="h1">
        Ders Toplulukları
      </Typography>
      <Typography color="text.secondary">
        Üyesi olduğunuz topluluklarda duyuruları, tartışmaları, ders dokümanlarını ve çalışma
        gruplarını bulabilirsiniz.
      </Typography>

      {communities.isPending ? (
        <Stack direction="row" spacing={1} alignItems="center">
          <CircularProgress size={20} />
          <Typography color="text.secondary">Topluluklar yükleniyor…</Typography>
        </Stack>
      ) : communities.isError && items.length === 0 ? (
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={() => void communities.refetch()}>
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(communities.error, "Topluluklar yüklenemedi.")}
        </Alert>
      ) : items.length === 0 ? (
        <EmptyState
          illustration="communities"
          title="Henüz bir ders topluluğuna üye değilsiniz"
          description="Ders kataloğundan bir dersin topluluğuna katıldığınızda burada görünür."
          action={
            <Button component={RouterLink} to={`${prefix}/courses`} variant="contained">
              Derslere göz at
            </Button>
          }
        />
      ) : (
        <List disablePadding>
          {items.map((community) => (
            <ListItemButton
              key={community.id}
              divider
              component={RouterLink}
              to={communityPath(prefix, community.id)}
              sx={{ gap: 3 }}
            >
              <CourseCodeBadge code={community.code} />
              <ListItemText
                primary={community.name}
                secondary={`${community.code} · ${community.member_count} üye${community.is_member ? "" : " · Üye değilsiniz"}`}
                sx={wrapText}
              />
            </ListItemButton>
          ))}
        </List>
      )}
    </Stack>
  );
}
