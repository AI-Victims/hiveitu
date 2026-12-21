import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Container,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import { api } from "../../../app/api";
import {
  type StudyGroupsApi,
  invalidateStudyGroupMembershipQueries,
  useAnswerInvitation,
  useDecideJoinRequest,
  useGroup,
  useInviteMember,
  useJoinGroup,
  useJoinRequests,
  useLeaveGroup,
  useMembers,
  useRemoveMember,
  useRequestToJoin,
  useTransferOwnership,
} from "../api";
import { GroupMembersSection } from "../components/GroupMembersSection";
import { GroupThreadSection } from "../components/GroupThreadSection";
import { OwnerManagementSection } from "../components/OwnerManagementSection";
import { getErrorMessage } from "../errors";
import { formatDateTime } from "../messages";
import { useStudyGroupsBasePath } from "../paths";

interface StudyGroupDetailPageProps {
  client?: StudyGroupsApi;
}

export function StudyGroupDetailPage({
  client = api,
}: StudyGroupDetailPageProps) {
  const { groupId: rawGroupId } = useParams();
  const groupId = Number(rawGroupId);
  const validGroupId = Number.isInteger(groupId) && groupId > 0;
  const basePath = useStudyGroupsBasePath();
  const queryClient = useQueryClient();

  const [actionFeedback, setActionFeedback] = useState<{
    severity: "info" | "success" | "warning" | "error";
    message: string;
  } | null>(null);
  const [invitationBusy, setInvitationBusy] = useState(false);
  const [leaveDialogOpen, setLeaveDialogOpen] = useState(false);
  const [pendingRequestUserIds, setPendingRequestUserIds] = useState<
    Set<number>
  >(() => new Set());
  const [requestFeedback, setRequestFeedback] = useState<{
    severity: "info" | "success" | "error";
    message: string;
  } | null>(null);
  const [inviteFeedback, setInviteFeedback] = useState<{
    severity: "success" | "error";
    message: string;
  } | null>(null);
  const [membersFeedback, setMembersFeedback] = useState<{
    severity: "success" | "error";
    message: string;
  } | null>(null);

  const groupQuery = useGroup(validGroupId ? groupId : 0, client);
  const group = groupQuery.data;
  const isMember =
    group?.my_status === "owner" || group?.my_status === "member";
  const isOwner = group?.my_status === "owner";

  const membersQuery = useMembers(
    validGroupId ? groupId : 0,
    Boolean(isMember),
    client,
  );
  const members = useMemo(
    () => membersQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [membersQuery.data],
  );
  const memberIds = useMemo(
    () => new Set(members.map((member) => member.user.id)),
    [members],
  );

  const joinRequestsQuery = useJoinRequests(
    validGroupId ? groupId : 0,
    Boolean(isOwner),
    client,
  );
  const joinRequests = useMemo(
    () => joinRequestsQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [joinRequestsQuery.data],
  );

  const joinMutation = useJoinGroup(client);
  const leaveMutation = useLeaveGroup(client);
  const requestToJoinMutation = useRequestToJoin(client);
  const answerInvitationMutation = useAnswerInvitation(client);
  const decideJoinRequestMutation = useDecideJoinRequest(groupId, client);
  const inviteMemberMutation = useInviteMember(groupId, client);
  const removeMemberMutation = useRemoveMember(groupId, client);
  const transferOwnershipMutation = useTransferOwnership(groupId, client);

  useEffect(() => {
    setActionFeedback(null);
    setRequestFeedback(null);
    setInviteFeedback(null);
    setMembersFeedback(null);
  }, [groupId]);

  const handleAccessRevoked = useCallback(() => {
    setActionFeedback({
      severity: "warning",
      message:
        "Bu grubun başlığına erişiminiz sona erdi. Grup durumu yenileniyor.",
    });
    void invalidateStudyGroupMembershipQueries(queryClient, groupId);
  }, [queryClient, groupId]);

  async function handleJoin() {
    setActionFeedback(null);
    try {
      await joinMutation.mutateAsync(groupId);
      setActionFeedback({
        severity: "success",
        message: "Çalışma grubuna katıldınız.",
      });
    } catch (err) {
      setActionFeedback({
        severity: "error",
        message: getErrorMessage(err, "Gruba katılınamadı."),
      });
    }
  }

  async function handleRequestToJoin() {
    setActionFeedback(null);
    try {
      await requestToJoinMutation.mutateAsync(groupId);
      setActionFeedback({
        severity: "success",
        message: "Katılma isteği gönderildi.",
      });
    } catch (err) {
      setActionFeedback({
        severity: "error",
        message: getErrorMessage(err, "Katılma isteği gönderilemedi."),
      });
    }
  }

  async function handleAnswerInvitation(accept: boolean) {
    if (invitationBusy) return;
    setInvitationBusy(true);
    setActionFeedback(null);
    try {
      const result = await answerInvitationMutation.mutateAsync({
        groupId,
        accept,
      });
      if (result.alreadyAnswered) {
        setActionFeedback({
          severity: "info",
          message: "Bu davet zaten yanıtlandı.",
        });
      } else {
        setActionFeedback({
          severity: "success",
          message: accept
            ? "Davet kabul edildi; gruba katıldınız."
            : "Davet reddedildi.",
        });
      }
    } catch (err) {
      setActionFeedback({
        severity: "error",
        message: getErrorMessage(err, "Davet yanıtlanamadı."),
      });
    } finally {
      setInvitationBusy(false);
    }
  }

  async function handleLeaveConfirm() {
    setLeaveDialogOpen(false);
    setActionFeedback(null);
    try {
      await leaveMutation.mutateAsync(groupId);
      setActionFeedback({
        severity: "info",
        message: "Gruptan ayrıldınız.",
      });
    } catch (err) {
      setActionFeedback({
        severity: "error",
        message: getErrorMessage(err, "Gruptan ayrılma işlemi başarısız."),
      });
    }
  }

  async function handleDecideJoinRequest(userId: number, accept: boolean) {
    if (pendingRequestUserIds.has(userId)) return;
    setPendingRequestUserIds((prev) => new Set(prev).add(userId));
    setRequestFeedback(null);
    try {
      const result = await decideJoinRequestMutation.mutateAsync({
        userId,
        accept,
      });
      if (result.alreadyDecided) {
        setRequestFeedback({
          severity: "info",
          message: "Bu katılma isteği zaten yanıtlandı.",
        });
      } else {
        setRequestFeedback({
          severity: "success",
          message: accept
            ? "Katılma isteği onaylandı."
            : "Katılma isteği reddedildi.",
        });
      }
    } catch (err) {
      setRequestFeedback({
        severity: "error",
        message: getErrorMessage(err, "İstek yanıtlanamadı."),
      });
    } finally {
      setPendingRequestUserIds((prev) => {
        const next = new Set(prev);
        next.delete(userId);
        return next;
      });
    }
  }

  async function handleInviteMember(userId: number): Promise<boolean> {
    setInviteFeedback(null);
    try {
      await inviteMemberMutation.mutateAsync(userId);
      setInviteFeedback({
        severity: "success",
        message: "Davet gönderildi.",
      });
      return true;
    } catch (err) {
      setInviteFeedback({
        severity: "error",
        message: getErrorMessage(err, "Davet gönderilemedi."),
      });
      return false;
    }
  }

  async function handleRemoveMember(userId: number) {
    setMembersFeedback(null);
    try {
      await removeMemberMutation.mutateAsync(userId);
      setMembersFeedback({
        severity: "success",
        message: "Üye gruptan çıkarıldı.",
      });
    } catch (err) {
      setMembersFeedback({
        severity: "error",
        message: getErrorMessage(err, "Üye çıkarılamadı."),
      });
    }
  }

  async function handleTransferOwnership(userId: number) {
    setMembersFeedback(null);
    try {
      await transferOwnershipMutation.mutateAsync(userId);
      setMembersFeedback({
        severity: "success",
        message: "Grup sahipliği devredildi.",
      });
    } catch (err) {
      setMembersFeedback({
        severity: "error",
        message: getErrorMessage(err, "Sahiplik devredilemedi."),
      });
    }
  }

  if (!validGroupId) {
    return (
      <Container maxWidth="md" disableGutters>
        <Stack spacing={2}>
          <Button
            component={RouterLink}
            to={basePath}
            startIcon={<ArrowBackIcon />}
            sx={{ alignSelf: "flex-start" }}
          >
            Çalışma gruplarına dön
          </Button>
          <Alert severity="error">Geçersiz çalışma grubu adresi.</Alert>
        </Stack>
      </Container>
    );
  }

  return (
    <Container maxWidth="md" disableGutters>
      <Stack spacing={3}>
        <Button
          component={RouterLink}
          to={basePath}
          startIcon={<ArrowBackIcon />}
          sx={{ alignSelf: "flex-start" }}
        >
          Çalışma gruplarına dön
        </Button>

        {groupQuery.isLoading ? (
          <Stack direction="row" spacing={1} alignItems="center">
            <CircularProgress size={20} />
            <Typography color="text.secondary">
              Çalışma grubu yükleniyor…
            </Typography>
          </Stack>
        ) : groupQuery.error ? (
          <Alert severity="error">
            {getErrorMessage(
              groupQuery.error,
              "Çalışma grubu bilgileri yüklenemedi.",
            )}
          </Alert>
        ) : group ? (
          <>
            <Paper variant="outlined" sx={{ p: 2 }}>
              <Stack spacing={1.5}>
                <Stack
                  direction={{ xs: "column", sm: "row" }}
                  justifyContent="space-between"
                  alignItems={{ xs: "flex-start", sm: "center" }}
                  spacing={1}
                >
                  <Typography
                    variant="h5"
                    component="h1"
                    sx={{ fontWeight: 700, overflowWrap: "anywhere" }}
                  >
                    {group.name}
                  </Typography>
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                    <Chip
                      size="small"
                      label={
                        group.visibility === "public"
                          ? "Açık grup"
                          : "Özel grup"
                      }
                      variant="outlined"
                    />
                    <Chip
                      size="small"
                      label={`${group.member_count} üye`}
                      variant="outlined"
                    />
                  </Stack>
                </Stack>

                {group.description ? (
                  <Typography
                    variant="body1"
                    color="text.secondary"
                    sx={{ overflowWrap: "anywhere" }}
                  >
                    {group.description}
                  </Typography>
                ) : null}

                <Typography variant="caption" color="text.secondary">
                  Sahip: {group.owner.full_name} · Oluşturulma:{" "}
                  {formatDateTime(group.created_at)}
                </Typography>

                {actionFeedback ? (
                  <Alert severity={actionFeedback.severity}>
                    {actionFeedback.message}
                  </Alert>
                ) : null}

                {group.my_status === "none" && group.visibility === "public" ? (
                  <Button
                    variant="contained"
                    disabled={joinMutation.isPending}
                    onClick={() => void handleJoin()}
                    sx={{ alignSelf: { xs: "stretch", sm: "flex-start" } }}
                  >
                    {joinMutation.isPending ? "Katılınıyor…" : "Gruba katıl"}
                  </Button>
                ) : null}

                {((group.my_status === "none" &&
                  group.visibility === "private") ||
                  (group.my_status === "removed" &&
                    group.visibility === "private")) ? (
                  <Button
                    variant="contained"
                    disabled={requestToJoinMutation.isPending}
                    onClick={() => void handleRequestToJoin()}
                    sx={{ alignSelf: { xs: "stretch", sm: "flex-start" } }}
                  >
                    {requestToJoinMutation.isPending
                      ? "Gönderiliyor…"
                      : "Katılma isteği gönder"}
                  </Button>
                ) : null}

                {group.my_status === "removed" &&
                group.visibility === "public" ? (
                  <Alert severity="warning">
                    Gruptan çıkarıldınız; ancak sahibin davetiyle gruba
                    dönebilirsiniz.
                  </Alert>
                ) : null}

                {group.my_status === "requested" ? (
                  <Alert severity="info">
                    Katılma isteğiniz grup sahibinin onayını bekliyor.
                  </Alert>
                ) : null}

                {group.my_status === "invited" ? (
                  <Stack spacing={1.5}>
                    <Alert severity="info">
                      Bu çalışma grubuna davet edildiniz.
                    </Alert>
                    <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
                      <Button
                        variant="contained"
                        disabled={invitationBusy}
                        onClick={() => void handleAnswerInvitation(true)}
                      >
                        Daveti kabul et
                      </Button>
                      <Button
                        variant="outlined"
                        disabled={invitationBusy}
                        onClick={() => void handleAnswerInvitation(false)}
                      >
                        Reddet
                      </Button>
                    </Stack>
                  </Stack>
                ) : null}

                {group.my_status === "member" ? (
                  <Button
                    variant="outlined"
                    color="error"
                    disabled={leaveMutation.isPending}
                    onClick={() => setLeaveDialogOpen(true)}
                    sx={{ alignSelf: { xs: "stretch", sm: "flex-start" } }}
                  >
                    Gruptan ayrıl
                  </Button>
                ) : null}

                {group.my_status === "owner" ? (
                  <Typography variant="body2" color="text.secondary">
                    Bu grubun sahibisiniz. Gruptan ayrılmadan önce sahipliği
                    başka bir üyeye devretmelisiniz.
                  </Typography>
                ) : null}
              </Stack>
            </Paper>

            {!isMember ? (
              <Paper variant="outlined" sx={{ p: 2 }}>
                <Alert severity="info">
                  Grup başlığı ve üye listesi yalnızca grubun üyelerine görünür.
                </Alert>
              </Paper>
            ) : (
              <>
                <GroupThreadSection
                  groupId={group.id}
                  client={client}
                  onAccessRevoked={handleAccessRevoked}
                />

                {isOwner ? (
                  <OwnerManagementSection
                    key={group.id}
                    group={group}
                    memberIds={memberIds}
                    client={client}
                    joinRequests={joinRequests}
                    isLoadingRequests={joinRequestsQuery.isLoading}
                    requestsError={
                      joinRequestsQuery.error
                        ? getErrorMessage(
                            joinRequestsQuery.error,
                            "Katılma istekleri yüklenemedi.",
                          )
                        : null
                    }
                    hasNextRequests={joinRequestsQuery.hasNextPage}
                    isFetchingNextRequests={joinRequestsQuery.isFetchingNextPage}
                    onLoadMoreRequests={() =>
                      void joinRequestsQuery.fetchNextPage()
                    }
                    pendingRequestUserIds={pendingRequestUserIds}
                    onDecideRequest={handleDecideJoinRequest}
                    requestFeedback={requestFeedback}
                    onInvite={handleInviteMember}
                    isInviting={inviteMemberMutation.isPending}
                    inviteFeedback={inviteFeedback}
                  />
                ) : null}

                <GroupMembersSection
                  group={group}
                  members={members}
                  isLoading={membersQuery.isLoading}
                  errorMessage={
                    membersQuery.error
                      ? getErrorMessage(
                          membersQuery.error,
                          "Üyeler yüklenemedi.",
                        )
                      : null
                  }
                  hasNextPage={membersQuery.hasNextPage}
                  isFetchingNextPage={membersQuery.isFetchingNextPage}
                  onLoadMore={() => void membersQuery.fetchNextPage()}
                  onRemoveMember={handleRemoveMember}
                  onTransferOwnership={handleTransferOwnership}
                  isRemoving={removeMemberMutation.isPending}
                  isTransferring={transferOwnershipMutation.isPending}
                  actionFeedback={membersFeedback}
                />
              </>
            )}
          </>
        ) : null}
      </Stack>

      <Dialog
        open={leaveDialogOpen}
        onClose={() => setLeaveDialogOpen(false)}
        fullWidth
        maxWidth="xs"
      >
        <DialogTitle>Gruptan ayrıl</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Bu çalışma grubundan ayrılmak istediğinize emin misiniz? Grup
            başlığına erişiminiz sona erecektir.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setLeaveDialogOpen(false)}>Vazgeç</Button>
          <Button
            variant="contained"
            color="error"
            onClick={() => void handleLeaveConfirm()}
          >
            Gruptan ayrıl
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
}
