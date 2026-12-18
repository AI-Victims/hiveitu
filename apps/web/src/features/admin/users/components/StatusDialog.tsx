import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
} from "@mui/material";
import { useState } from "react";

import { type AdminUser, useSetStatus } from "../api";
import { errorMessage } from "../errors";

interface Props {
  user: AdminUser;
  onClose: () => void;
}

/** Askıya alma ve etkinleştirme her zaman onaydan sonra gönderilir. */
export function StatusDialog({ user, onClose }: Props) {
  const mutation = useSetStatus();
  // Hedef, diyalog açılırken sabitlenir: açıkken satır yenilense de düğme ve gövde değişmez.
  const [suspend] = useState(() => user.status === "active");
  const action = suspend ? "Askıya al" : "Etkinleştir";

  return (
    <Dialog open onClose={onClose} aria-labelledby="status-title" fullWidth maxWidth="xs">
      <DialogTitle id="status-title">{suspend ? "Hesabı askıya al" : "Hesabı etkinleştir"}</DialogTitle>
      <DialogContent>
        <DialogContentText sx={{ overflowWrap: "anywhere" }}>
          {user.full_name} · {user.email}
        </DialogContentText>
        <DialogContentText sx={{ mt: 1 }}>
          {suspend
            ? "Kullanıcının açık oturumları hemen kapanır."
            : "Kullanıcı yeniden giriş yaparak hesabını kullanabilir."}
        </DialogContentText>
        {mutation.isError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {errorMessage(mutation.error)}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={mutation.isPending}>
          Vazgeç
        </Button>
        <Button
          variant="contained"
          color={suspend ? "error" : "primary"}
          disabled={mutation.isPending}
          onClick={() =>
            mutation.mutate(
              { userId: user.id, value: suspend ? "suspended" : "active" },
              { onSuccess: onClose },
            )
          }
        >
          {action}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
