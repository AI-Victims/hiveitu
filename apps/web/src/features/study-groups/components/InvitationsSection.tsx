import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Divider,
  Link,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import type { StudyGroupInvitation } from "../api";
import { formatDateTime } from "../messages";
import { studyGroupDetailPath } from "../paths";

interface InvitationsSectionProps {
  invitations: readonly StudyGroupInvitation[];
  isLoading: boolean;
  errorMessage?: string | null;
  feedback?: { severity: "info" | "success" | "error"; message: string } | null;
  pendingGroupIds: ReadonlySet<number>;
  onAccept: (groupId: number) => void;
  onDecline: (groupId: number) => void;
  hasNextPage?: boolean;
  isFetchingNextPage?: boolean;
  onLoadMore?: () => void;
  basePath: string;
}

export function InvitationsSection({
  invitations,
  isLoading,
  errorMessage,
  feedback,
  pendingGroupIds,
  onAccept,
  onDecline,
  hasNextPage,
  isFetchingNextPage,
  onLoadMore,
  basePath,
}: InvitationsSectionProps) {
  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Stack spacing={2}>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
          <Typography variant="h6" component="h2">
            Bekleyen Davetlerim
          </Typography>
          <Chip size="small" label={invitations.length} color="primary" variant="outlined" />
        </Stack>

        {feedback ? <Alert severity={feedback.severity}>{feedback.message}</Alert> : null}
        {errorMessage ? <Alert severity="error">{errorMessage}</Alert> : null}

        {isLoading ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography variant="body2" color="text.secondary">
              Davetler yükleniyor…
            </Typography>
          </Stack>
        ) : invitations.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            Bekleyen davetiniz bulunmuyor.
          </Typography>
        ) : (
          <Stack divider={<Divider flexItem />} spacing={2}>
            {invitations.map((invitation) => {
              const isPending = pendingGroupIds.has(invitation.group.id);
              return (
                <Stack
                  key={invitation.group.id}
                  spacing={1}
                  data-testid={`invitation-item-${invitation.group.id}`}
                >
                  <Stack
                    direction={{ xs: "column", sm: "row" }}
                    justifyContent="space-between"
                    alignItems={{ xs: "flex-start", sm: "center" }}
                    spacing={1}
                  >
                    <Link
                      component={RouterLink}
                      to={studyGroupDetailPath(basePath, invitation.group.id)}
                      underline="hover"
                      variant="subtitle1"
                      sx={{ fontWeight: 600, overflowWrap: "anywhere" }}
                    >
                      {invitation.group.name}
                    </Link>
                    <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                      <Chip
                        size="small"
                        label={
                          invitation.group.visibility === "public"
                            ? "Açık grup"
                            : "Özel grup"
                        }
                        variant="outlined"
                      />
                      <Chip
                        size="small"
                        label={`${invitation.group.member_count} üye`}
                        variant="outlined"
                      />
                    </Stack>
                  </Stack>

                  {invitation.group.description ? (
                    <Typography
                      variant="body2"
                      color="text.secondary"
                      sx={{ overflowWrap: "anywhere" }}
                    >
                      {invitation.group.description}
                    </Typography>
                  ) : null}

                  <Typography variant="caption" color="text.secondary">
                    Davet eden: {invitation.invited_by.full_name} ·{" "}
                    {formatDateTime(invitation.created_at)}
                  </Typography>

                  <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
                    <Button
                      variant="contained"
                      size="small"
                      disabled={isPending}
                      onClick={() => onAccept(invitation.group.id)}
                    >
                      Kabul et
                    </Button>
                    <Button
                      variant="outlined"
                      size="small"
                      disabled={isPending}
                      onClick={() => onDecline(invitation.group.id)}
                    >
                      Reddet
                    </Button>
                  </Stack>
                </Stack>
              );
            })}
          </Stack>
        )}

        {hasNextPage && onLoadMore ? (
          <Button
            variant="text"
            onClick={onLoadMore}
            disabled={isFetchingNextPage}
            sx={{ alignSelf: "flex-start" }}
          >
            {isFetchingNextPage ? "Yükleniyor…" : "Daha fazla davet yükle"}
          </Button>
        ) : null}
      </Stack>
    </Paper>
  );
}
