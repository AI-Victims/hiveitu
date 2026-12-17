import { Alert, Button, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle } from "@mui/material";
import { useRef } from "react";

import { type SlideDocument, useRemoveDocument } from "../api";
import { DOCUMENT_MESSAGES, SlidesApiError, errorMessage } from "../errors";
import { wrapText } from "./common";

type Props = { courseId: number; document: SlideDocument; onClose: () => void; onDone: (message: string) => void };

/** Kaldırma onayı. 404: doküman zaten kaldırılmış; liste yenilenir ve pencere kapanır. */
export function RemoveDocumentDialog({ courseId, document, onClose, onDone }: Props) {
  const remove = useRemoveDocument(courseId, document.id);
  const sending = useRef(false);
  const busy = remove.isPending;

  const confirm = () => {
    if (sending.current) return;
    sending.current = true;
    remove.mutate(undefined, {
      onSuccess: () => onDone("Doküman kaldırıldı."),
      onError: (error) => {
        if (error instanceof SlidesApiError && error.code === "DOCUMENT_NOT_FOUND") onDone("Doküman zaten kaldırılmış.");
      },
      onSettled: () => {
        sending.current = false;
      },
    });
  };

  return (
    <Dialog open fullWidth onClose={() => !busy && onClose()} disableEscapeKeyDown={busy}>
      <DialogTitle>Dokümanı kaldır</DialogTitle>
      <DialogContent>
        <DialogContentText sx={wrapText}>
          “{document.title}” kaldırılacak. Bu dokümana sorulan sorular ve cevapları da silinir; bu işlem geri alınamaz.
        </DialogContentText>
        {remove.isError && (
          <Alert severity="error" sx={{ mt: 2, ...wrapText }}>
            {errorMessage(remove.error, {
              ...DOCUMENT_MESSAGES,
              NETWORK_ERROR: "Bağlantı koptu; doküman kaldırılmış olabilir. Yeniden denemeden önce listeyi kontrol edin.",
            })}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Vazgeç
        </Button>
        <Button color="error" variant="contained" onClick={confirm} disabled={busy}>
          Kaldır
        </Button>
      </DialogActions>
    </Dialog>
  );
}
