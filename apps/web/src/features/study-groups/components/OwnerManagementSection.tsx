import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Divider,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";

import type { StudyGroupJoinRequest } from "../api";
import { formatDateTime } from "../messages";

interface OwnerManagementSectionProps {
  joinRequests: readonly StudyGroupJoinRequest[];
  isLoadingRequests: boolean;
  requestsError?: string | null;
  hasNextRequests?: boolean;
  isFetchingNextRequests?: boolean;
  onLoadMoreRequests?: () => void;
  pendingRequestUserIds: ReadonlySet<number>;
  onDecideRequest: (userId: number, accept: boolean) => Promise<void>;
  requestFeedback?: {
    severity: "info" | "success" | "error";
    message: string;
  } | null;
  onInvite: (userId: number) => Promise<boolean | void>;
  isInviting: boolean;
  inviteFeedback?: { severity: "success" | "error"; message: string } | null;
}

export function OwnerManagementSection({
  joinRequests,
  isLoadingRequests,
  requestsError,
  hasNextRequests,
  isFetchingNextRequests,
  onLoadMoreRequests,
  pendingRequestUserIds,
  onDecideRequest,
  requestFeedback,
  onInvite,
  isInviting,
  inviteFeedback,
}: OwnerManagementSectionProps) {
  const [userIdInput, setUserIdInput] = useState("");
  const [inviteFieldError, setInviteFieldError] = useState<string | null>(null);

  async function handleInviteSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = userIdInput.trim();
    const parsed = Number(trimmed);
    if (!trimmed || !Number.isInteger(parsed) || parsed <= 0) {
      setInviteFieldError("Geçerli bir pozitif kullanıcı ID'si girin.");
      return;
    }
    setInviteFieldError(null);
    const ok = await onInvite(parsed);
    if (ok !== false) {
      setUserIdInput("");
    }
  }

  return (
    <Stack spacing={2} data-testid="owner-management-section">
      <Paper variant="outlined" sx={{ p: 2 }}>
        <Stack spacing={2}>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
            <Typography variant="h6" component="h2">
              Bekleyen Katılma İstekleri
            </Typography>
            <Chip size="small" label={joinRequests.length} variant="outlined" />
          </Stack>

          {requestFeedback ? (
            <Alert severity={requestFeedback.severity}>
              {requestFeedback.message}
            </Alert>
          ) : null}
          {requestsError ? <Alert severity="error">{requestsError}</Alert> : null}

          {isLoadingRequests ? (
            <Stack direction="row" spacing={1} alignItems="center">
              <CircularProgress size={20} />
              <Typography variant="body2" color="text.secondary">
                Katılma istekleri yükleniyor…
              </Typography>
            </Stack>
          ) : joinRequests.length === 0 ? (
            <Typography variant="body2" color="text.secondary">
              Bekleyen katılma isteği yok.
            </Typography>
          ) : (
            <Stack divider={<Divider flexItem />} spacing={1.5}>
              {joinRequests.map((req) => {
                const isBusy = pendingRequestUserIds.has(req.user.id);
                return (
                  <Stack
                    key={req.user.id}
                    direction={{ xs: "column", sm: "row" }}
                    justifyContent="space-between"
                    alignItems={{ xs: "flex-start", sm: "center" }}
                    spacing={1}
                    data-testid={`join-request-${req.user.id}`}
                  >
                    <Stack spacing={0.25}>
                      <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                        {req.user.full_name}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        İstek zamanı: {formatDateTime(req.created_at)}
                      </Typography>
                    </Stack>
                    <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
                      <Button
                        size="small"
                        variant="contained"
                        disabled={isBusy}
                        onClick={() => void onDecideRequest(req.user.id, true)}
                      >
                        Onayla
                      </Button>
                      <Button
                        size="small"
                        variant="outlined"
                        disabled={isBusy}
                        onClick={() => void onDecideRequest(req.user.id, false)}
                      >
                        Reddet
                      </Button>
                    </Stack>
                  </Stack>
                );
              })}
            </Stack>
          )}

          {hasNextRequests && onLoadMoreRequests ? (
            <Button
              variant="text"
              onClick={onLoadMoreRequests}
              disabled={isFetchingNextRequests}
              sx={{ alignSelf: "flex-start" }}
            >
              {isFetchingNextRequests ? "Yükleniyor…" : "Daha fazla istek yükle"}
            </Button>
          ) : null}
        </Stack>
      </Paper>

      <Paper variant="outlined" sx={{ p: 2 }}>
        <Stack component="form" spacing={1.5} onSubmit={handleInviteSubmit} noValidate>
          <Typography variant="h6" component="h2">
            Üye Davet Et
          </Typography>
          {inviteFeedback ? (
            <Alert severity={inviteFeedback.severity}>
              {inviteFeedback.message}
            </Alert>
          ) : null}
          <Stack
            direction={{ xs: "column", sm: "row" }}
            spacing={1.5}
            alignItems={{ xs: "stretch", sm: "flex-start" }}
          >
            <TextField
              label="Kullanıcı ID"
              type="number"
              value={userIdInput}
              onChange={(event) => setUserIdInput(event.target.value)}
              error={Boolean(inviteFieldError)}
              helperText={
                inviteFieldError ??
                "Davet edilecek topluluk üyesinin sayısal kullanıcı kimliği"
              }
              inputProps={{ min: 1, step: 1 }}
              fullWidth
              disabled={isInviting}
            />
            <Button
              type="submit"
              variant="contained"
              disabled={isInviting}
              sx={{ flexShrink: 0 }}
            >
              {isInviting ? "Gönderiliyor…" : "Davet gönder"}
            </Button>
          </Stack>
        </Stack>
      </Paper>
    </Stack>
  );
}
