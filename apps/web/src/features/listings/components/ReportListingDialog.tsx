import {
  Alert,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";

import { REPORT_REASON_MAX, validateReportReason } from "../form";

interface ReportListingDialogProps {
  open: boolean;
  listingTitle: string;
  submitting: boolean;
  serverError: string;
  onClose: () => void;
  onSubmit: (reason: string) => Promise<boolean>;
}

export function ReportListingDialog({
  open,
  listingTitle,
  submitting,
  serverError,
  onClose,
  onSubmit,
}: ReportListingDialogProps) {
  const [reason, setReason] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  function handleClose() {
    if (submitting) {
      return;
    }
    setReason("");
    setValidationError(null);
    onClose();
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const error = validateReportReason(reason);
    setValidationError(error);
    if (error) {
      return;
    }
    const ok = await onSubmit(reason.trim());
    if (ok) {
      setReason("");
      setValidationError(null);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={handleClose}
      fullWidth
      maxWidth="sm"
      aria-labelledby="report-listing-dialog-title"
    >
      <form onSubmit={handleSubmit} noValidate>
        <DialogTitle id="report-listing-dialog-title">İlanı bildir</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            <Typography variant="body2" color="text.secondary">
              &ldquo;{listingTitle}&rdquo; ilanını neden moderatör incelemesine göndermek
              istediğinizi belirtin. İlan, yönetici incelemesine kadar görünür kalır.
            </Typography>
            {serverError ? <Alert severity="error">{serverError}</Alert> : null}
            <TextField
              id="report-reason"
              label="Bildirim gerekçesi"
              placeholder="Örn. Uygunsuz içerik veya yanıltıcı bilgi içeriyor."
              multiline
              minRows={3}
              value={reason}
              onChange={(event) => {
                setReason(event.target.value);
                if (validationError) {
                  setValidationError(null);
                }
              }}
              error={Boolean(validationError)}
              helperText={
                validationError ?? `${reason.trim().length}/${REPORT_REASON_MAX} karakter`
              }
              slotProps={{ htmlInput: { maxLength: REPORT_REASON_MAX } }}
              fullWidth
              required
            />
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2, flexWrap: "wrap", gap: 1 }}>
          <Button type="button" variant="outlined" onClick={handleClose} disabled={submitting}>
            Vazgeç
          </Button>
          <Button type="submit" variant="contained" color="error" disabled={submitting}>
            {submitting ? <CircularProgress size={20} color="inherit" /> : "Bildirimi gönder"}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
