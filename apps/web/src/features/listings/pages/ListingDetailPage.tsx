import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Container,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  LinearProgress,
  List,
  ListItem,
  ListItemText,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import {
  isStudentUser,
  useCancelListingMutation,
  useCurrentUserQuery,
  useJoinListingMutation,
  useLeaveListingMutation,
  useListingDetailQuery,
  useReportListingMutation,
} from "../api";
import { ListingCover } from "../components/ListingCover";
import { ReportListingDialog } from "../components/ReportListingDialog";
import { SessionGate } from "../components/SessionGate";
import { errorMessage, extractErrorCode } from "../errors";
import {
  categoryLabel,
  formatListingDateTime,
  isListingStarted,
  remainingSpots,
} from "../form";

function parseListingId(raw: string | undefined): number | null {
  if (!raw || !/^\d+$/.test(raw)) {
    return null;
  }
  const value = Number(raw);
  return Number.isSafeInteger(value) && value > 0 ? value : null;
}

function ListingDetailBody({ listingId }: { listingId: number }) {
  const [actionError, setActionError] = useState("");
  const [actionSuccess, setActionSuccess] = useState("");
  const [cancelDialogOpen, setCancelDialogOpen] = useState(false);
  const [reportDialogOpen, setReportDialogOpen] = useState(false);
  const [reportServerError, setReportServerError] = useState("");
  const [reported, setReported] = useState(false);

  const userQuery = useCurrentUserQuery(true);
  const detailQuery = useListingDetailQuery(listingId, true);
  const joinMutation = useJoinListingMutation();
  const leaveMutation = useLeaveListingMutation();
  const cancelMutation = useCancelListingMutation(listingId);
  const reportMutation = useReportListingMutation();

  const isStudent = isStudentUser(userQuery.data);
  const canUseStudentActions = userQuery.isSuccess && isStudent;

  if (detailQuery.isPending) {
    return (
      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ py: 4 }}>
        <CircularProgress size={22} />
        <Typography color="text.secondary">İlan detayı yükleniyor…</Typography>
      </Stack>
    );
  }

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <Stack spacing={2}>
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={() => void detailQuery.refetch()}>
              Tekrar dene
            </Button>
          }
        >
          {errorMessage(detailQuery.error, "İlan detayı yüklenemedi.")}
        </Alert>
        <Box>
          <Button component={RouterLink} to="/listings" startIcon={<ArrowBackIcon />}>
            İlanlara dön
          </Button>
        </Box>
      </Stack>
    );
  }

  const listing = detailQuery.data;
  const started = isListingStarted(listing.starts_at);
  const remaining = remainingSpots(listing);
  const progress = Math.min(
    100,
    Math.round((listing.participant_count / Math.max(1, listing.capacity)) * 100),
  );
  const isCancelled = listing.status === "cancelled";
  const canManageActive =
    canUseStudentActions &&
    listing.can_manage &&
    !listing.is_removed &&
    !isCancelled &&
    !started;
  const canJoinOrLeave = canUseStudentActions && !listing.can_manage && !started;
  const canReport = !listing.can_manage && !listing.is_removed;

  async function handleJoin() {
    setActionError("");
    setActionSuccess("");
    try {
      await joinMutation.mutateAsync(listing.id);
      setActionSuccess("İlana katıldınız.");
    } catch (error) {
      setActionError(errorMessage(error, "İlana katılınamadı."));
    }
  }

  async function handleLeave() {
    setActionError("");
    setActionSuccess("");
    try {
      await leaveMutation.mutateAsync(listing.id);
      setActionSuccess("İlandan ayrıldınız.");
    } catch (error) {
      setActionError(errorMessage(error, "İlandan ayrılınamadı."));
    }
  }

  async function handleConfirmCancel() {
    setActionError("");
    setActionSuccess("");
    try {
      await cancelMutation.mutateAsync();
      setCancelDialogOpen(false);
      setActionSuccess("İlan iptal edildi.");
    } catch (error) {
      setCancelDialogOpen(false);
      setActionError(errorMessage(error, "İlan iptal edilemedi."));
    }
  }

  async function handleReportSubmit(reason: string): Promise<boolean> {
    setReportServerError("");
    setActionError("");
    setActionSuccess("");
    try {
      await reportMutation.mutateAsync({ listingId: listing.id, reason });
      setReported(true);
      setReportDialogOpen(false);
      setActionSuccess("Bildiriminiz yöneticilere iletildi.");
      return true;
    } catch (error) {
      const code = extractErrorCode(error);
      if (code === "ALREADY_REPORTED") {
        setReported(true);
      }
      setReportServerError(errorMessage(error, "Bildirim gönderilemedi."));
      return false;
    }
  }

  return (
    <Stack spacing={3}>
      <Box>
        <Button component={RouterLink} to="/listings" startIcon={<ArrowBackIcon />}>
          İlanlara dön
        </Button>
      </Box>

      {listing.is_removed ? (
        <Alert severity="warning">Bu ilan bir moderatör tarafından kaldırıldı.</Alert>
      ) : null}
      {actionSuccess ? <Alert severity="success">{actionSuccess}</Alert> : null}
      {actionError ? <Alert severity="error">{actionError}</Alert> : null}

      <Paper variant="outlined" sx={{ overflow: "hidden" }}>
        {!listing.is_removed ? (
          <ListingCover category={listing.category} dimmed={isCancelled} maxHeight={220} />
        ) : null}
        <Stack spacing={2.5} sx={{ p: { xs: 2, md: 3 } }}>
          <Stack direction="row" flexWrap="wrap" gap={1}>
            <Chip label={categoryLabel(listing.category)} color="primary" size="small" />
            {listing.is_removed ? (
              <Chip label="Kaldırıldı" color="error" size="small" />
            ) : isCancelled ? (
              <Chip label="İptal edildi" color="error" size="small" />
            ) : started ? (
              <Chip label="Zamanı geçti" color="default" size="small" />
            ) : remaining === 0 ? (
              <Chip label="Dolu" color="warning" size="small" />
            ) : null}
            {listing.can_manage ? (
              <Chip label="İlanım" color="info" variant="outlined" size="small" />
            ) : listing.is_participant ? (
              <Chip label="Katıldın" color="success" variant="outlined" size="small" />
            ) : null}
          </Stack>

          <Typography variant="h4" component="h1" sx={{ overflowWrap: "anywhere" }}>
            {listing.is_removed ? "Kaldırılan ilan" : listing.title}
          </Typography>

          <Stack spacing={0.75}>
            <Typography variant="body1" sx={{ overflowWrap: "anywhere" }}>
              <strong>Açan:</strong> {listing.author.full_name}
            </Typography>
            {!listing.is_removed ? (
              <Typography variant="body1" sx={{ overflowWrap: "anywhere" }}>
                <strong>Yer:</strong> {listing.place}
              </Typography>
            ) : null}
            <Typography variant="body1">
              <strong>Başlangıç:</strong> {formatListingDateTime(listing.starts_at)}
            </Typography>
          </Stack>

          {!listing.is_removed && listing.description ? (
            <Box>
              <Divider sx={{ mb: 2 }} />
              <Typography
                variant="body1"
                sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}
              >
                {listing.description}
              </Typography>
            </Box>
          ) : null}

          <Box>
            <Stack
              direction="row"
              justifyContent="space-between"
              alignItems="center"
              flexWrap="wrap"
              gap={1}
              sx={{ mb: 0.5 }}
            >
              <Typography variant="subtitle1" fontWeight={600}>
                Doluluk: {listing.participant_count}/{listing.capacity}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {remaining > 0 ? `${remaining} boş yer` : "Boş yer yok"}
              </Typography>
            </Stack>
            <LinearProgress
              variant="determinate"
              value={progress}
              color={remaining === 0 ? "warning" : "primary"}
              aria-label="İlan doluluk oranı"
            />
          </Box>

          <Stack direction="row" flexWrap="wrap" gap={1.5}>
            {canManageActive ? (
              <>
                <Button
                  component={RouterLink}
                  to={`/listings/${listing.id}/edit`}
                  variant="outlined"
                >
                  Düzenle
                </Button>
                <Button
                  type="button"
                  variant="outlined"
                  color="error"
                  disabled={cancelMutation.isPending}
                  onClick={() => setCancelDialogOpen(true)}
                >
                  İlanı iptal et
                </Button>
              </>
            ) : null}

            {canJoinOrLeave ? (
              listing.is_participant ? (
                <Button
                  type="button"
                  variant="outlined"
                  color="warning"
                  disabled={leaveMutation.isPending}
                  onClick={() => void handleLeave()}
                >
                  {leaveMutation.isPending ? "Ayrılıyor…" : "İlandan ayrıl"}
                </Button>
              ) : !listing.is_removed && !isCancelled ? (
                remaining > 0 ? (
                  <Button
                    type="button"
                    variant="contained"
                    disabled={joinMutation.isPending}
                    onClick={() => void handleJoin()}
                  >
                    {joinMutation.isPending ? "Katılıyor…" : "İlana katıl"}
                  </Button>
                ) : (
                  <Button type="button" variant="contained" disabled>
                    İlan dolu
                  </Button>
                )
              ) : null
            ) : null}

            {canReport ? (
              <Button
                type="button"
                variant="outlined"
                color="error"
                disabled={reported}
                onClick={() => {
                  setReportServerError("");
                  setReportDialogOpen(true);
                }}
              >
                {reported ? "Bildirildi" : "Bildir"}
              </Button>
            ) : null}
          </Stack>
        </Stack>
      </Paper>

      <Paper variant="outlined" sx={{ p: { xs: 2, md: 3 } }}>
        <Stack spacing={1.5}>
          <Typography variant="h6" component="h2">
            Katılımcılar
          </Typography>
          {listing.is_removed ? (
            <Typography color="text.secondary">
              Bu ilan kaldırıldığı için katılımcı listesi gizlenmiştir.
            </Typography>
          ) : listing.participants === null ? (
            <Typography color="text.secondary">
              Katılımcı isimlerini yalnızca ilanı açan kişi ve katılımcılar görebilir.
            </Typography>
          ) : listing.participants.length === 0 ? (
            <Typography color="text.secondary">Henüz katılımcı yok.</Typography>
          ) : (
            <List dense disablePadding>
              {listing.participants.map((participant) => (
                <ListItem key={participant.id} disableGutters>
                  <ListItemText primary={participant.full_name} />
                </ListItem>
              ))}
            </List>
          )}
        </Stack>
      </Paper>

      <Dialog
        open={cancelDialogOpen}
        onClose={() => {
          if (!cancelMutation.isPending) {
            setCancelDialogOpen(false);
          }
        }}
        aria-labelledby="cancel-listing-dialog-title"
      >
        <DialogTitle id="cancel-listing-dialog-title">İlanı iptal et</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary">
            Bu ilanı iptal etmek istediğinize emin misiniz? İptal edilen ilana yeni katılım alınmaz
            ve bu işlem geri alınamaz.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2, flexWrap: "wrap", gap: 1 }}>
          <Button
            type="button"
            variant="outlined"
            disabled={cancelMutation.isPending}
            onClick={() => setCancelDialogOpen(false)}
          >
            Vazgeç
          </Button>
          <Button
            type="button"
            variant="contained"
            color="error"
            disabled={cancelMutation.isPending}
            onClick={() => void handleConfirmCancel()}
          >
            {cancelMutation.isPending ? "İptal ediliyor…" : "Evet, iptal et"}
          </Button>
        </DialogActions>
      </Dialog>

      <ReportListingDialog
        open={reportDialogOpen}
        listingTitle={listing.title}
        submitting={reportMutation.isPending}
        serverError={reportServerError}
        onClose={() => setReportDialogOpen(false)}
        onSubmit={handleReportSubmit}
      />
    </Stack>
  );
}

export function ListingDetailPage() {
  const { listingId } = useParams<{ listingId: string }>();
  const validId = parseListingId(listingId);

  return (
    <SessionGate>
      <Container maxWidth="md" sx={{ py: { xs: 1, md: 2 } }}>
        {validId === null ? (
          <Stack spacing={2}>
            <Alert severity="error">Geçersiz ilan numarası.</Alert>
            <Box>
              <Button component={RouterLink} to="/listings" startIcon={<ArrowBackIcon />}>
                İlanlara dön
              </Button>
            </Box>
          </Stack>
        ) : (
          <ListingDetailBody key={validId} listingId={validId} />
        )}
      </Container>
    </SessionGate>
  );
}
