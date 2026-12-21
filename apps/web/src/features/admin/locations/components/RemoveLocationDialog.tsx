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
import { useRemoveLocation } from "../api";
import type { Location } from "../validation";

interface Props {
  location: Location;
  onClose: () => void;
  onRemoved: (message: string) => void;
}

/** Kaldırma onay ister; hata olursa (ör. yaklaşan etkinlik, 409) mesajla açık kalır. */
export function RemoveLocationDialog({ location, onClose, onRemoved }: Props) {
  const remove = useRemoveLocation();
  const confirm = () => remove.mutate(location.id, { onSuccess: () => onRemoved(`“${location.name}” kaldırıldı.`) });

  return (
    <Dialog open fullWidth maxWidth="xs" onClose={onClose} aria-labelledby="remove-location-title">
      <DialogTitle id="remove-location-title">Kampüs noktasını kaldır</DialogTitle>
      <DialogContent>
        <DialogContentText sx={{ overflowWrap: "anywhere" }}>
          {location.name} haritadan ve check-in listesinden kaldırılacak. Devam etmek istiyor musunuz?
        </DialogContentText>
        {remove.isError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {errorMessage(remove.error)}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={remove.isPending}>
          Vazgeç
        </Button>
        <Button color="error" variant="contained" onClick={confirm} disabled={remove.isPending}>
          Kaldır
        </Button>
      </DialogActions>
    </Dialog>
  );
}
