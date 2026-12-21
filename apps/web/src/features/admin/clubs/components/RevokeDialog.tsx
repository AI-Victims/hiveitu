import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
} from "@mui/material";

import { errorMessage } from "../../common/errors";
import { type AdminUser, useRevokeRepresentative } from "../api";

interface Props {
  clubId: number;
  clubName: string;
  user: AdminUser;
  onClose: () => void;
}

/** Geri alma onay ister; başarılı olunca kapanır, hata olursa mesajla açık kalır. */
export function RevokeDialog({ clubId, clubName, user, onClose }: Props) {
  const revoke = useRevokeRepresentative();
  const confirm = () => revoke.mutate({ clubId, userId: user.id }, { onSuccess: onClose });

  return (
    <Dialog open fullWidth maxWidth="xs" onClose={onClose} aria-labelledby="revoke-title">
      <DialogTitle id="revoke-title">Temsilciliği geri al</DialogTitle>
      <DialogContent>
        <DialogContentText sx={{ overflowWrap: "anywhere" }}>
          {user.full_name} artık {clubName} adına etkinlik yayımlayamayacak. Başka bir kulübün temsilcisi
          değilse kulüp temsilcisi rolü de kalkar.
        </DialogContentText>
        {revoke.isError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {errorMessage(revoke.error)}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={revoke.isPending}>
          Vazgeç
        </Button>
        <Button color="error" variant="contained" onClick={confirm} disabled={revoke.isPending}>
          Geri al
        </Button>
      </DialogActions>
    </Dialog>
  );
}
