import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useNavigate, useParams } from "react-router-dom";

import {
  useCommunityQuery,
  useJoinCommunityMutation,
  useLeaveCommunityMutation,
} from "../api";
import { AnnouncementsSection } from "../components/AnnouncementsSection";
import { MembersSection } from "../components/MembersSection";
import { ThreadsSection } from "../components/ThreadsSection";
import { errorMessage } from "../errors";
import {
  parseId,
  slidesCoursePath,
  studyGroupsPath,
  useEmbedPrefix,
  wrapText,
} from "../paths";

export function CommunityPage() {
  const params = useParams();
  const navigate = useNavigate();
  const prefix = useEmbedPrefix();
  const courseId = parseId(params.courseId);
  const routeCommunityId = parseId(params.communityId);
  const invalidParams =
    (params.courseId !== undefined && courseId === null) ||
    (params.communityId !== undefined && routeCommunityId === null);

  const communityQuery = useCommunityQuery({
    courseId: params.courseId !== undefined ? courseId : null,
    communityId: params.communityId !== undefined ? routeCommunityId : null,
  });
  const joinMutation = useJoinCommunityMutation();
  const leaveMutation = useLeaveCommunityMutation();
  const [actionError, setActionError] = useState<string | null>(null);

  if (invalidParams) {
    return <Alert severity="warning">Topluluk bağlantısı geçersiz.</Alert>;
  }
  if (communityQuery.isPending) {
    return (
      <Stack direction="row" spacing={1} alignItems="center" sx={{ py: 4 }}>
        <CircularProgress size={22} />
        <Typography color="text.secondary">Topluluk yükleniyor…</Typography>
      </Stack>
    );
  }
  if (communityQuery.isError || !communityQuery.data) {
    return (
      <Stack spacing={2}>
        <Button component={RouterLink} to={`${prefix}/communities`} startIcon={<ArrowBackIcon />} sx={{ alignSelf: "flex-start" }}>
          Topluluklar
        </Button>
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={() => void communityQuery.refetch()}>
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(communityQuery.error, "Topluluk yüklenemedi.")}
        </Alert>
      </Stack>
    );
  }

  const community = communityQuery.data;

  async function handleJoin() {
    setActionError(null);
    try {
      await joinMutation.mutateAsync(community.id);
    } catch (error) {
      setActionError(errorMessage(error, "Topluluğa katılınamadı."));
    }
  }

  async function handleLeave() {
    setActionError(null);
    try {
      await leaveMutation.mutateAsync(community.id);
      void navigate(`${prefix}/communities`);
    } catch (error) {
      setActionError(errorMessage(error, "Topluluktan ayrılınamadı."));
    }
  }

  return (
    <Stack spacing={2} sx={{ width: "100%", minWidth: 0, py: 2 }}>
      <Button
        component={RouterLink}
        to={`${prefix}/communities`}
        startIcon={<ArrowBackIcon />}
        sx={{ alignSelf: "flex-start" }}
      >
        Topluluklar
      </Button>

      <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }}>
        <Stack spacing={1.5}>
          <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap" alignItems="center">
            <Typography variant="subtitle1" color="primary" fontWeight={700}>
              {community.code}
            </Typography>
            <Chip size="small" label={`${community.member_count} üye`} />
            {community.is_member ? <Chip size="small" color="success" label="Üyesiniz" /> : null}
            {community.can_moderate ? <Chip size="small" color="secondary" label="Moderatör" /> : null}
          </Stack>
          <Typography variant="h5" component="h1" fontWeight={700} sx={wrapText}>
            {community.name}
          </Typography>
          {!community.is_member ? (
            <Alert severity="info">
              {community.can_moderate
                ? "Bu topluluğun üyesi değilsiniz. Katıldığınızda ders dokümanları ve çalışma grupları açılır."
                : "Topluluğun adını ve duyurularını görebilirsiniz. Katıldığınızda tartışma başlıkları, ders dokümanları ve çalışma grupları açılır."}
            </Alert>
          ) : null}
          {actionError ? <Alert severity="error">{actionError}</Alert> : null}
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
            {community.is_member ? (
              <Button
                variant="outlined"
                color="error"
                onClick={() => void handleLeave()}
                disabled={leaveMutation.isPending}
              >
                {leaveMutation.isPending ? <CircularProgress size={20} color="inherit" /> : "Topluluktan ayrıl"}
              </Button>
            ) : (
              <Button
                variant="contained"
                onClick={() => void handleJoin()}
                disabled={joinMutation.isPending}
              >
                {joinMutation.isPending ? <CircularProgress size={20} color="inherit" /> : "Topluluğa katıl"}
              </Button>
            )}
          </Stack>
        </Stack>
      </Paper>

      <AnnouncementsSection communityId={community.id} canModerate={community.can_moderate} />

      {community.is_member || community.can_moderate ? (
        <MembersSection communityId={community.id} canModerate={community.can_moderate} />
      ) : null}

      {community.is_member ? (
        <Paper variant="outlined" sx={{ p: 2, minWidth: 0 }}>
          <Stack spacing={1.5}>
            <Typography variant="h6" component="h2">
              Topluluk Alanları
            </Typography>
            <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
              {community.course_id !== null ? (
                <Button
                  component={RouterLink}
                  to={slidesCoursePath(prefix, community.course_id)}
                  variant="outlined"
                >
                  Ders Dokümanları
                </Button>
              ) : null}
              <Button
                component={RouterLink}
                to={studyGroupsPath(prefix, community.id)}
                variant="outlined"
              >
                Çalışma Grupları
              </Button>
            </Stack>
          </Stack>
        </Paper>
      ) : null}

      {community.is_member || community.can_moderate ? (
        <ThreadsSection
          communityId={community.id}
          prefix={prefix}
          canModerate={community.can_moderate}
        />
      ) : null}
    </Stack>
  );
}
