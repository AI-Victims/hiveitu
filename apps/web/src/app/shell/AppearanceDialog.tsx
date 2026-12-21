import { Button, Dialog, DialogActions, DialogContent, DialogTitle } from "@mui/material";

import { AppearanceControls } from "./AppearanceControls";

/** X'teki "Görünüm" gibi koyu mod anahtarı ve isimsiz dört renk paleti kutusu (#363). */
export function AppearanceDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="xs" aria-labelledby="appearance-title">
      <DialogTitle id="appearance-title" sx={{ textAlign: "center", fontWeight: 700 }}>
        Görünüm
      </DialogTitle>
      <DialogContent>
        <AppearanceControls />
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 3 }}>
        <Button variant="contained" fullWidth onClick={onClose}>
          Tamam
        </Button>
      </DialogActions>
    </Dialog>
  );
}
