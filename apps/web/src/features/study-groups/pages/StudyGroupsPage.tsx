import AddIcon from "@mui/icons-material/Add";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Container,
  MenuItem,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
} from "@mui/material";
import { useMemo, useState } from "react";
import { Link as RouterLink, useNavigate, useSearchParams } from "react-router-dom";

import { api } from "../../../app/api";
import { EmptyState } from "../../../components/EmptyState";
import {
  type StudyGroupCreate,
  type StudyGroupsApi,
  useAnswerInvitation,
  useCommunity,
  useCommunityGroups,
  useCreateGroup,
  useJoinGroup,
  useMyCommunities,
  useMyGroups,
  useMyInvitations,
  useRequestToJoin,
} from "../api";
import { CreateGroupDialog } from "../components/CreateGroupDialog";
import { GroupCard } from "../components/GroupCard";
import { InvitationsSection } from "../components/InvitationsSection";
import { getErrorMessage, isUnauthorized } from "../errors";
import {
  studyGroupDetailPath,
  useIsEmbedMode,
  useStudyGroupsBasePath,
} from "../paths";

interface StudyGroupsPageProps {
  client?: StudyGroupsApi;
}

type ActiveTab = "community" | "mine";

export function StudyGroupsPage({ client = api }: StudyGroupsPageProps) {
  const navigate = useNavigate();
  const basePath = useStudyGroupsBasePath();
  const isEmbed = useIsEmbedMode();
  const [searchParams, setSearchParams] = useSearchParams();

  const [activeTab, setActiveTab] = useState<ActiveTab>("community");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [pendingInvitationIds, setPendingInvitationIds] = useState<Set<number>>(
    () => new Set(),
  );
  const [busyGroupIds, setBusyGroupIds] = useState<Set<number>>(
    () => new Set(),
  );
  const [invitationFeedback, setInvitationFeedback] = useState<{
    severity: "info" | "success" | "error";
    message: string;
  } | null>(null);
  const [groupFeedback, setGroupFeedback] = useState<{
    severity: "info" | "success" | "error";
    message: string;
  } | null>(null);

  const communitiesQuery = useMyCommunities(client);
  const listedCommunities = useMemo(
    () => communitiesQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [communitiesQuery.data],
  );

  const rawCommunityParam = searchParams.get("communityId");
  const parsedCommunityParam = rawCommunityParam
    ? Number(rawCommunityParam)
    : null;
  const validCommunityParam =
    parsedCommunityParam !== null &&
    Number.isInteger(parsedCommunityParam) &&
    parsedCommunityParam > 0
      ? parsedCommunityParam
      : null;

  const missingCommunityParamId =
    validCommunityParam !== null &&
    !listedCommunities.some((c) => c.id === validCommunityParam)
      ? validCommunityParam
      : null;
  const deepLinkedCommunityQuery = useCommunity(missingCommunityParamId, client);

  const communities = useMemo(() => {
    const extra = deepLinkedCommunityQuery.data;
    if (
      extra &&
      extra.is_member &&
      !listedCommunities.some((c) => c.id === extra.id)
    ) {
      return [...listedCommunities, extra];
    }
    return listedCommunities;
  }, [listedCommunities, deepLinkedCommunityQuery.data]);

  // Ders detayından gelen bağlantı: kullanıcının o derse ait topluluğu varsa onu önceden seçer.
  const rawCourseParam = searchParams.get("courseId");
  const parsedCourseParam = rawCourseParam ? Number(rawCourseParam) : null;
  const validCourseParam =
    parsedCourseParam !== null && Number.isInteger(parsedCourseParam) && parsedCourseParam > 0
      ? parsedCourseParam
      : null;
  const courseCommunityId =
    validCourseParam !== null
      ? communities.find((community) => community.course_id === validCourseParam)?.id
      : undefined;

  const selectedCommunityId =
    validCommunityParam ?? courseCommunityId ?? communities[0]?.id ?? null;

  const invitationsQuery = useMyInvitations(client);
  const invitations = useMemo(
    () => invitationsQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [invitationsQuery.data],
  );

  const myGroupsQuery = useMyGroups(client);
  const myGroups = useMemo(
    () => myGroupsQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [myGroupsQuery.data],
  );

  const communityGroupsQuery = useCommunityGroups(selectedCommunityId, client);
  const communityGroups = useMemo(
    () => communityGroupsQuery.data?.pages.flatMap((page) => page.items) ?? [],
    [communityGroupsQuery.data],
  );

  const createMutation = useCreateGroup(client);
  const joinMutation = useJoinGroup(client);
  const requestToJoinMutation = useRequestToJoin(client);
  const answerInvitationMutation = useAnswerInvitation(client);

  const unauthorized =
    isUnauthorized(communitiesQuery.error) ||
    isUnauthorized(invitationsQuery.error) ||
    isUnauthorized(myGroupsQuery.error) ||
    isUnauthorized(communityGroupsQuery.error);

  function handleSelectCommunity(nextValue: string) {
    const nextParams = new URLSearchParams(searchParams);
    if (nextValue) {
      nextParams.set("communityId", nextValue);
    } else {
      nextParams.delete("communityId");
    }
    nextParams.delete("courseId");
    setSearchParams(nextParams, { replace: true });
  }

  async function handleAnswerInvitation(groupId: number, accept: boolean) {
    if (pendingInvitationIds.has(groupId)) return;
    setPendingInvitationIds((prev) => new Set(prev).add(groupId));
    setInvitationFeedback(null);
    try {
      const result = await answerInvitationMutation.mutateAsync({
        groupId,
        accept,
      });
      if (result.alreadyAnswered) {
        setInvitationFeedback({
          severity: "info",
          message: "Bu davet zaten yanıtlandı.",
        });
      } else {
        setInvitationFeedback({
          severity: "success",
          message: accept
            ? "Davet kabul edildi; gruba katıldınız."
            : "Davet reddedildi.",
        });
      }
    } catch (err) {
      setInvitationFeedback({
        severity: "error",
        message: getErrorMessage(err, "Davet yanıtlanamadı."),
      });
    } finally {
      setPendingInvitationIds((prev) => {
        const next = new Set(prev);
        next.delete(groupId);
        return next;
      });
    }
  }

  async function handleJoinGroup(groupId: number) {
    if (busyGroupIds.has(groupId)) return;
    setBusyGroupIds((prev) => new Set(prev).add(groupId));
    setGroupFeedback(null);
    try {
      await joinMutation.mutateAsync(groupId);
      setGroupFeedback({
        severity: "success",
        message: "Çalışma grubuna katıldınız.",
      });
    } catch (err) {
      setGroupFeedback({
        severity: "error",
        message: getErrorMessage(err, "Gruba katılınamadı."),
      });
    } finally {
      setBusyGroupIds((prev) => {
        const next = new Set(prev);
        next.delete(groupId);
        return next;
      });
    }
  }

  async function handleRequestToJoin(groupId: number) {
    if (busyGroupIds.has(groupId)) return;
    setBusyGroupIds((prev) => new Set(prev).add(groupId));
    setGroupFeedback(null);
    try {
      await requestToJoinMutation.mutateAsync(groupId);
      setGroupFeedback({
        severity: "success",
        message: "Katılma isteği gönderildi.",
      });
    } catch (err) {
      setGroupFeedback({
        severity: "error",
        message: getErrorMessage(err, "Katılma isteği gönderilemedi."),
      });
    } finally {
      setBusyGroupIds((prev) => {
        const next = new Set(prev);
        next.delete(groupId);
        return next;
      });
    }
  }

  async function handleCreateGroup(payload: StudyGroupCreate) {
    setCreateError(null);
    try {
      const created = await createMutation.mutateAsync(payload);
      setDialogOpen(false);
      navigate(studyGroupDetailPath(basePath, created.id));
    } catch (err) {
      setCreateError(getErrorMessage(err, "Çalışma grubu oluşturulamadı."));
    }
  }

  const canCreate = communities.length > 0 && !unauthorized;

  function openCreateDialog() {
    setCreateError(null);
    setDialogOpen(true);
  }

  const selectValue = communities.some((c) => c.id === selectedCommunityId)
    ? String(selectedCommunityId)
    : "";

  return (
    <Container maxWidth="md" disableGutters>
      <Stack spacing={3}>
        <Stack
          direction={{ xs: "column", sm: "row" }}
          justifyContent="space-between"
          alignItems={{ xs: "stretch", sm: "center" }}
          spacing={1.5}
        >
          <Box>
            <Typography variant="h5" component="h1" sx={{ fontWeight: 700 }}>
              Çalışma Grupları
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Topluluklarınızdaki çalışma gruplarına katılın, grup açın veya
              davetlerinizi yönetin.
            </Typography>
          </Box>
          <Button
            variant="contained"
            startIcon={<AddIcon />}
            disabled={!canCreate}
            onClick={openCreateDialog}
            sx={{ flexShrink: 0 }}
          >
            Yeni grup oluştur
          </Button>
        </Stack>

        {unauthorized ? (
          <Alert
            severity="warning"
            action={
              !isEmbed ? (
                <Button
                  color="inherit"
                  size="small"
                  component={RouterLink}
                  to="/auth/login"
                >
                  Giriş yap
                </Button>
              ) : undefined
            }
          >
            Çalışma gruplarını görüntülemek için giriş yapmalısınız.
          </Alert>
        ) : null}

        <InvitationsSection
          invitations={invitations}
          isLoading={invitationsQuery.isLoading}
          errorMessage={
            invitationsQuery.error && !unauthorized
              ? getErrorMessage(invitationsQuery.error, "Davetler yüklenemedi.")
              : null
          }
          feedback={invitationFeedback}
          pendingGroupIds={pendingInvitationIds}
          onAccept={(groupId) => void handleAnswerInvitation(groupId, true)}
          onDecline={(groupId) => void handleAnswerInvitation(groupId, false)}
          hasNextPage={invitationsQuery.hasNextPage}
          isFetchingNextPage={invitationsQuery.isFetchingNextPage}
          onLoadMore={() => void invitationsQuery.fetchNextPage()}
          basePath={basePath}
        />

        {groupFeedback ? (
          <Alert severity={groupFeedback.severity}>
            {groupFeedback.message}
          </Alert>
        ) : null}

        <Box sx={{ borderBottom: 1, borderColor: "divider" }}>
          <Tabs
            value={activeTab}
            onChange={(_, value: ActiveTab) => setActiveTab(value)}
            variant="scrollable"
            scrollButtons="auto"
          >
            <Tab value="community" label="Topluluk Grupları" />
            <Tab value="mine" label="Üyesi Olduğum Gruplar" />
          </Tabs>
        </Box>

        {activeTab === "community" ? (
          <Stack spacing={2}>
            {communitiesQuery.isLoading ? (
              <Stack direction="row" spacing={1} alignItems="center">
                <CircularProgress size={20} />
                <Typography variant="body2" color="text.secondary">
                  Topluluklar yükleniyor…
                </Typography>
              </Stack>
            ) : communitiesQuery.error && !unauthorized ? (
              <Alert severity="error">
                {getErrorMessage(
                  communitiesQuery.error,
                  "Topluluklar yüklenemedi.",
                )}
              </Alert>
            ) : unauthorized ? null : communities.length === 0 && !selectedCommunityId ? (
              <EmptyState
                illustration="study-groups"
                title="Henüz bir topluluğa üye değilsiniz"
                description="Çalışma gruplarını görmek veya grup açmak için önce bir ders topluluğuna katılın."
                action={
                  <Button
                    component={RouterLink}
                    to={isEmbed ? "/embed/courses" : "/courses"}
                    variant="contained"
                  >
                    Derslere göz at
                  </Button>
                }
              />
            ) : (
              <>
                {communities.length > 0 ? (
                  <TextField
                    select
                    label="Topluluk seçin"
                    value={selectValue}
                    onChange={(event) =>
                      handleSelectCommunity(event.target.value)
                    }
                    fullWidth
                  >
                    {communities.map((community) => (
                      <MenuItem key={community.id} value={String(community.id)}>
                        {community.code} — {community.name}
                      </MenuItem>
                    ))}
                  </TextField>
                ) : null}

                {communityGroupsQuery.isLoading ? (
                  <Stack direction="row" spacing={1} alignItems="center">
                    <CircularProgress size={20} />
                    <Typography variant="body2" color="text.secondary">
                      Gruplar yükleniyor…
                    </Typography>
                  </Stack>
                ) : communityGroupsQuery.error && !unauthorized ? (
                  <Alert severity="error">
                    {getErrorMessage(
                      communityGroupsQuery.error,
                      "Topluluk grupları yüklenemedi.",
                    )}
                  </Alert>
                ) : communityGroups.length === 0 ? (
                  <EmptyState
                    // Boş topluluklar arasında metin aynı kalır; anahtar yeniden duyurulmasını sağlar.
                    key={selectedCommunityId}
                    illustration="study-groups"
                    title="Bu toplulukta henüz çalışma grubu yok"
                    description={
                      selectValue ? "Birlikte çalışmak için ilk grubu siz açabilirsiniz." : undefined
                    }
                    action={
                      selectValue ? (
                        <Button variant="contained" onClick={openCreateDialog}>
                          Grup oluştur
                        </Button>
                      ) : undefined
                    }
                  />
                ) : (
                  <Stack spacing={1.5}>
                    {communityGroups.map((group) => (
                      <GroupCard
                        key={group.id}
                        group={group}
                        basePath={basePath}
                        isBusy={
                          busyGroupIds.has(group.id) ||
                          pendingInvitationIds.has(group.id)
                        }
                        onJoin={(id) => void handleJoinGroup(id)}
                        onRequestJoin={(id) => void handleRequestToJoin(id)}
                        onAcceptInvitation={(id) =>
                          void handleAnswerInvitation(id, true)
                        }
                        onDeclineInvitation={(id) =>
                          void handleAnswerInvitation(id, false)
                        }
                      />
                    ))}
                    {communityGroupsQuery.hasNextPage ? (
                      <Button
                        variant="text"
                        onClick={() =>
                          void communityGroupsQuery.fetchNextPage()
                        }
                        disabled={communityGroupsQuery.isFetchingNextPage}
                        sx={{ alignSelf: "flex-start" }}
                      >
                        {communityGroupsQuery.isFetchingNextPage
                          ? "Yükleniyor…"
                          : "Daha fazla grup yükle"}
                      </Button>
                    ) : null}
                  </Stack>
                )}
              </>
            )}
          </Stack>
        ) : (
          <Stack spacing={2}>
            {myGroupsQuery.isLoading ? (
              <Stack direction="row" spacing={1} alignItems="center">
                <CircularProgress size={20} />
                <Typography variant="body2" color="text.secondary">
                  Gruplarınız yükleniyor…
                </Typography>
              </Stack>
            ) : myGroupsQuery.error && !unauthorized ? (
              <Alert severity="error">
                {getErrorMessage(
                  myGroupsQuery.error,
                  "Üyesi olduğunuz gruplar yüklenemedi.",
                )}
              </Alert>
            ) : unauthorized ? null : myGroups.length === 0 ? (
              <EmptyState
                illustration="study-groups"
                title="Henüz bir çalışma grubuna üye değilsiniz"
                description="Topluluklarınızdaki gruplara katılabilir ya da yeni bir grup açabilirsiniz."
                action={
                  <Button variant="contained" onClick={() => setActiveTab("community")}>
                    Topluluk gruplarına bak
                  </Button>
                }
              />
            ) : (
              <Stack spacing={1.5}>
                {myGroups.map((group) => (
                  <GroupCard
                    key={group.id}
                    group={group}
                    basePath={basePath}
                    isBusy={
                      busyGroupIds.has(group.id) ||
                      pendingInvitationIds.has(group.id)
                    }
                    onJoin={(id) => void handleJoinGroup(id)}
                    onRequestJoin={(id) => void handleRequestToJoin(id)}
                    onAcceptInvitation={(id) =>
                      void handleAnswerInvitation(id, true)
                    }
                    onDeclineInvitation={(id) =>
                      void handleAnswerInvitation(id, false)
                    }
                  />
                ))}
                {myGroupsQuery.hasNextPage ? (
                  <Button
                    variant="text"
                    onClick={() => void myGroupsQuery.fetchNextPage()}
                    disabled={myGroupsQuery.isFetchingNextPage}
                    sx={{ alignSelf: "flex-start" }}
                  >
                    {myGroupsQuery.isFetchingNextPage
                      ? "Yükleniyor…"
                      : "Daha fazla grup yükle"}
                  </Button>
                ) : null}
              </Stack>
            )}
          </Stack>
        )}
      </Stack>

      <CreateGroupDialog
        open={dialogOpen}
        communities={communities}
        defaultCommunityId={selectedCommunityId}
        isSubmitting={createMutation.isPending}
        submitError={createError}
        onClose={() => setDialogOpen(false)}
        onSubmit={handleCreateGroup}
      />
    </Container>
  );
}
