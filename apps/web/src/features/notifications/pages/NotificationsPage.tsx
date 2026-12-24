import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  Paper,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { EmptyState } from "../../../components/EmptyState";
import {
  fetchThreadCommunityId,
  useMarkAllReadMutation,
  useMarkReadMutation,
  useNotificationsQuery,
  useUnreadCountQuery,
  type Notification,
} from "../api";
import { errorMessage } from "../errors";
import { formatDateTime, notificationTarget, notificationText } from "../eventText";

type Filter = "all" | "unread";

export function NotificationsPage() {
  const navigate = useNavigate();
  const [filter, setFilter] = useState<Filter>("all");
  const [openError, setOpenError] = useState<string | null>(null);

  const notifications = useNotificationsQuery();
  const unread = useUnreadCountQuery(true);
  const markRead = useMarkReadMutation();
  const markAllRead = useMarkAllReadMutation();

  const items = notifications.data?.pages.flatMap((page) => page.items) ?? [];
  const shown = filter === "unread" ? items.filter((n) => !n.is_read) : items;
  const unreadCount = unread.data ?? items.filter((n) => !n.is_read).length;

  async function openNotification(n: Notification) {
    setOpenError(null);
    if (!n.is_read) {
      markRead.mutate(n.id);
    }
    const target = notificationTarget(n);
    if (target === null) {
      return;
    }
    if (target.kind === "path") {
      navigate(target.to);
      return;
    }
    try {
      const communityId = await fetchThreadCommunityId(target.threadId);
      navigate(`/communities/${communityId}/threads/${target.threadId}`);
    } catch (error) {
      setOpenError(errorMessage(error));
    }
  }

  // Süzgeç yalnızca yüklenen bildirimlere bakar; okunmamışlar sonraki sayfalarda olabilir.
  const mayHaveOlderUnread =
    filter === "unread" && notifications.hasNextPage && unread.data !== 0;

  const actionError = markRead.error ?? markAllRead.error;

  return (
    <Box sx={{ width: "100%" }}>
      <Stack
        direction="row"
        spacing={1.5}
        useFlexGap
        sx={{ alignItems: "center", flexWrap: "wrap", mb: 2 }}
      >
        <Typography variant="h4" component="h1">
          Bildirimler
        </Typography>
        {unreadCount > 0 ? (
          <Chip color="error" label={`${unreadCount} okunmamış`} data-testid="unread-count" />
        ) : (
          <Chip variant="outlined" label="Tümü okundu" data-testid="unread-count" />
        )}
        <Button
          variant="outlined"
          onClick={() => markAllRead.mutate()}
          disabled={unreadCount === 0 || markAllRead.isPending}
          sx={{ ml: { sm: "auto" }, width: { xs: "100%", sm: "auto" }, minHeight: 44 }}
        >
          Tümünü okundu işaretle
        </Button>
      </Stack>

      <ToggleButtonGroup
        exclusive
        size="small"
        value={filter}
        onChange={(_event, value: Filter | null) => value && setFilter(value)}
        aria-label="Bildirim filtresi"
        sx={{ mb: 2 }}
      >
        <ToggleButton value="all">Tümü</ToggleButton>
        <ToggleButton value="unread">Okunmamış</ToggleButton>
      </ToggleButtonGroup>

      {actionError ? (
        <Alert severity="error" sx={{ mb: 2 }}>
          {errorMessage(actionError)}
        </Alert>
      ) : null}
      {openError ? (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setOpenError(null)}>
          {openError}
        </Alert>
      ) : null}

      {notifications.isPending ? (
        <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
          <CircularProgress aria-label="Bildirimler yükleniyor" />
        </Box>
      ) : notifications.isError ? (
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={() => void notifications.refetch()}>
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(notifications.error)}
        </Alert>
      ) : shown.length === 0 ? (
        <EmptyState
          illustration="notifications"
          title={
            mayHaveOlderUnread
              ? "Yüklenen bildirimlerde okunmamış yok"
              : filter === "unread"
                ? "Okunmamış bildiriminiz yok"
                : "Henüz bildiriminiz yok"
          }
          description={
            filter === "unread"
              ? undefined
              : "Tartışma yanıtları, grup davetleri ve ilan değişiklikleri burada görünür."
          }
          action={
            mayHaveOlderUnread ? (
              <Button
                variant="outlined"
                onClick={() => void notifications.fetchNextPage()}
                disabled={notifications.isFetchingNextPage}
              >
                {notifications.isFetchingNextPage ? "Yükleniyor…" : "Daha fazla yükle"}
              </Button>
            ) : undefined
          }
        />
      ) : (
        <Paper variant="outlined">
          <List disablePadding aria-label="Bildirim listesi">
            {shown.map((n, index) => (
              <NotificationRow
                key={n.id}
                notification={n}
                divider={index < shown.length - 1}
                onOpen={() => void openNotification(n)}
                onMarkRead={() => markRead.mutate(n.id)}
                markingRead={markRead.isPending && markRead.variables === n.id}
              />
            ))}
          </List>
          {notifications.hasNextPage ? (
            <Box sx={{ borderTop: 1, borderColor: "divider", textAlign: "center" }}>
              <Button
                fullWidth
                onClick={() => void notifications.fetchNextPage()}
                disabled={notifications.isFetchingNextPage}
                sx={{ minHeight: 44 }}
              >
                {notifications.isFetchingNextPage ? "Yükleniyor…" : "Daha fazla yükle"}
              </Button>
            </Box>
          ) : null}
        </Paper>
      )}
      {notifications.isFetchNextPageError ? (
        <Alert severity="error" sx={{ mt: 2 }}>
          {errorMessage(notifications.error)}
        </Alert>
      ) : null}
    </Box>
  );
}

interface NotificationRowProps {
  notification: Notification;
  divider: boolean;
  onOpen: () => void;
  onMarkRead: () => void;
  markingRead: boolean;
}

function NotificationRow({
  notification: n,
  divider,
  onOpen,
  onMarkRead,
  markingRead,
}: NotificationRowProps) {
  const unread = !n.is_read;
  return (
    <ListItem
      disablePadding
      divider={divider}
      data-testid={`notification-${n.id}`}
      data-unread={unread ? "true" : "false"}
      secondaryAction={
        unread ? (
          <Button size="small" onClick={onMarkRead} disabled={markingRead} sx={{ minHeight: 44 }}>
            Okundu işaretle
          </Button>
        ) : undefined
      }
      sx={{
        bgcolor: unread ? "action.selected" : "transparent",
        // Dar ekranda düğme metnin altına iner ve metinle aynı hizada durur.
        "& .MuiListItemSecondaryAction-root": {
          position: { xs: "static", sm: "absolute" },
          transform: { xs: "none", sm: "translateY(-50%)" },
          pl: { xs: 4, sm: 0 },
          pb: { xs: 0.5, sm: 0 },
        },
        flexWrap: { xs: "wrap", sm: "nowrap" },
        pr: { xs: 1, sm: 0 },
      }}
    >
      <ListItemButton onClick={onOpen} sx={{ alignItems: "flex-start", gap: 1.5, minHeight: 44 }}>
        <Box
          aria-hidden="true"
          sx={{
            width: 10,
            height: 10,
            borderRadius: "50%",
            mt: 1,
            flex: "none",
            bgcolor: unread ? "primary.main" : "transparent",
          }}
        />
        <ListItemText
          primary={notificationText(n)}
          secondary={formatDateTime(n.created_at)}
          slotProps={{
            primary: { sx: { fontWeight: unread ? 600 : 400 } },
          }}
        />
        {unread ? (
          <Box component="span" sx={visuallyHidden}>
            (okunmamış)
          </Box>
        ) : null}
      </ListItemButton>
    </ListItem>
  );
}

const visuallyHidden = {
  position: "absolute",
  width: "1px",
  height: "1px",
  overflow: "hidden",
  clip: "rect(0 0 0 0)",
  whiteSpace: "nowrap",
} as const;
