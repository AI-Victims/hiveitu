import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Divider,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";

import type { StudyGroup, StudyGroupMember } from "../api";
import { formatDateTime } from "../messages";

interface GroupMembersSectionProps {
  group: StudyGroup;
  members: readonly StudyGroupMember[];
  isLoading: boolean;
  errorMessage?: string | null;
  hasNextPage?: boolean;
  isFetchingNextPage?: boolean;
  onLoadMore?: () => void;
  onRemoveMember: (userId: number) => Promise<void>;
  onTransferOwnership: (userId: number) => Promise<void>;
  isRemoving?: boolean;
  isTransferring?: boolean;
  actionFeedback?: { severity: "success" | "error"; message: string } | null;
}

type ConfirmState =
  | { type: "remove"; member: StudyGroupMember }
  | { type: "transfer"; member: StudyGroupMember }
  | null;

export function GroupMembersSection({
  group,
  members,
  isLoading,
  errorMessage,
  hasNextPage,
  isFetchingNextPage,
  onLoadMore,
  onRemoveMember,
  onTransferOwnership,
  isRemoving = false,
  isTransferring = false,
  actionFeedback,
}: GroupMembersSectionProps) {
  const [confirmState, setConfirmState] = useState<ConfirmState>(null);
  const isOwner = group.my_status === "owner";
  const isActionBusy = isRemoving || isTransferring;

  async function handleConfirm() {
    if (!confirmState) return;
    const targetUserId = confirmState.member.user.id;
    const actionType = confirmState.type;
    setConfirmState(null);
    if (actionType === "remove") {
      await onRemoveMember(targetUserId);
    } else {
      await onTransferOwnership(targetUserId);
    }
  }

  return (
    <Paper variant="outlined" sx={{ p: 2 }} data-testid="group-members-section">
      <Stack spacing={2}>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
          <Typography variant="h6" component="h2">
            Üyeler
          </Typography>
          <Chip size="small" label={group.member_count} variant="outlined" />
        </Stack>

        {actionFeedback ? (
          <Alert severity={actionFeedback.severity}>{actionFeedback.message}</Alert>
        ) : null}
        {errorMessage ? <Alert severity="error">{errorMessage}</Alert> : null}

        {isLoading ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography variant="body2" color="text.secondary">
              Üyeler yükleniyor…
            </Typography>
          </Stack>
        ) : members.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            Üye listesi boş.
          </Typography>
        ) : (
          <Stack divider={<Divider flexItem />} spacing={1.5}>
            {members.map((member) => {
              const memberIsOwner = member.user.id === group.owner.id;
              return (
                <Stack
                  key={member.user.id}
                  direction={{ xs: "column", sm: "row" }}
                  justifyContent="space-between"
                  alignItems={{ xs: "flex-start", sm: "center" }}
                  spacing={1}
                  data-testid={`member-row-${member.user.id}`}
                >
                  <Stack spacing={0.25}>
                    <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                      <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                        {member.user.full_name}
                      </Typography>
                      {memberIsOwner ? (
                        <Chip size="small" label="Sahip" color="primary" />
                      ) : null}
                    </Stack>
                    <Typography variant="caption" color="text.secondary">
                      Katılım: {formatDateTime(member.joined_at)}
                    </Typography>
                  </Stack>

                  {isOwner && !memberIsOwner ? (
                    <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
                      <Button
                        size="small"
                        variant="outlined"
                        disabled={isActionBusy}
                        onClick={() =>
                          setConfirmState({ type: "transfer", member })
                        }
                      >
                        Sahipliği devret
                      </Button>
                      <Button
                        size="small"
                        variant="outlined"
                        color="error"
                        disabled={isActionBusy}
                        onClick={() =>
                          setConfirmState({ type: "remove", member })
                        }
                      >
                        Çıkar
                      </Button>
                    </Stack>
                  ) : null}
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
            {isFetchingNextPage ? "Yükleniyor…" : "Daha fazla üye yükle"}
          </Button>
        ) : null}
      </Stack>

      <Dialog
        open={confirmState !== null}
        onClose={() => setConfirmState(null)}
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>
          {confirmState?.type === "remove"
            ? "Üyeyi gruptan çıkar"
            : "Sahipliği devret"}
        </DialogTitle>
        <DialogContent>
          <DialogContentText>
            {confirmState?.type === "remove"
              ? `${confirmState.member.user.full_name} adlı üyeyi gruptan çıkarmak istediğinize emin misiniz? Çıkarılan üye açık gruba kendisi geri katılamaz.`
              : confirmState
                ? `Grup sahipliğini ${confirmState.member.user.full_name} adlı üyeye devretmek istediğinize emin misiniz? Siz grupta üye olarak kalırsınız.`
                : ""}
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmState(null)}>Vazgeç</Button>
          <Button
            variant="contained"
            color={confirmState?.type === "remove" ? "error" : "primary"}
            onClick={() => void handleConfirm()}
          >
            {confirmState?.type === "remove" ? "Üyeyi çıkar" : "Sahipliği devret"}
          </Button>
        </DialogActions>
      </Dialog>
    </Paper>
  );
}
