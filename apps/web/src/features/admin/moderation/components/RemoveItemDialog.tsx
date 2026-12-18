import { Button, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle } from "@mui/material";

import type { QueueItem } from "../api";
import { TYPE_LABELS } from "./common";

type Props = { item: QueueItem; onCancel: () => void; onConfirm: (item: QueueItem) => void };

/** Kaldırma geri alınamaz; önce onay istenir. */
export function RemoveItemDialog({ item, onCancel, onConfirm }: Props) {
  return (
    <Dialog open fullWidth onClose={onCancel} aria-labelledby="remove-item-title">
      <DialogTitle id="remove-item-title">İçeriği kaldır</DialogTitle>
      <DialogContent>
        <DialogContentText>
          Bu {TYPE_LABELS[item.item_type].toLocaleLowerCase("tr-TR")} herkese “bir moderatör tarafından
          kaldırıldı” olarak görünecek ve yazarına bildirim gidecek. Devam etmek istiyor musunuz?
        </DialogContentText>
      </DialogContent>
      <DialogActions>
        <Button onClick={onCancel}>Vazgeç</Button>
        <Button color="error" variant="contained" onClick={() => onConfirm(item)}>
          Kaldır
        </Button>
      </DialogActions>
    </Dialog>
  );
}
