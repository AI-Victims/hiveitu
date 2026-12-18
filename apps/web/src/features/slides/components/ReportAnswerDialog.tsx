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

import { wrapText } from "./common";

export const REPORT_REASON_MAX = 500;

function validateReason(value: string): string | null {
  const trimmed = value.trim();
  if (trimmed.length === 0) return "Bildirim gerekçesi boş olamaz.";
  if (trimmed.length > REPORT_REASON_MAX) return `Gerekçe en fazla ${REPORT_REASON_MAX} karakter olabilir.`;
  return null;
}

interface ReportAnswerDialogProps {
  open: boolean;
  questionText: string;
  submitting: boolean;
  serverError: string;
  onClose: () => void;
  onSubmit: (reason: string) => Promise<boolean>;
}

export function ReportAnswerDialog({
  open,
  questionText,
  submitting,
  serverError,
  onClose,
  onSubmit,
}: ReportAnswerDialogProps) {
  const [reason, setReason] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  function handleClose() {
    if (submitting) return;
    setReason("");
    setValidationError(null);
    onClose();
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const error = validateReason(reason);
    setValidationError(error);
    if (error) return;
    const done = await onSubmit(reason.trim());
    if (done) {
      setReason("");
      setValidationError(null);
    }
  }

  return (
    <Dialog open={open} onClose={handleClose} fullWidth maxWidth="sm" aria-labelledby="report-answer-dialog-title">
      <form onSubmit={handleSubmit} noValidate>
        <DialogTitle id="report-answer-dialog-title">Yanlış cevabı bildir</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            <Typography variant="body2" color="text.secondary" sx={wrapText}>
              &ldquo;{questionText}&rdquo; sorusuna verilen cevabı neden moderatör incelemesine
              göndermek istediğinizi belirtin. Cevap, inceleme tamamlanana kadar görünür kalır.
            </Typography>
            {serverError ? <Alert severity="error">{serverError}</Alert> : null}
            <TextField
              id="report-answer-reason"
              label="Bildirim gerekçesi"
              placeholder="Örn. Slaytta bu bilgi geçmiyor veya cevap yanlış."
              multiline
              minRows={3}
              value={reason}
              onChange={(event) => {
                setReason(event.target.value);
                if (validationError) setValidationError(null);
              }}
              error={Boolean(validationError)}
              helperText={validationError ?? `${reason.trim().length}/${REPORT_REASON_MAX} karakter`}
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
