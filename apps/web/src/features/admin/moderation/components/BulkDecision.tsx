import {
  Box,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  FormControlLabel,
  Typography,
} from "@mui/material";
import { useState } from "react";

import type { BulkAction } from "../api";

const touch = { minHeight: 44 } as const;

const TEXTS: Record<BulkAction, { button: string; title: (count: number) => string; body: string }> = {
  remove: {
    button: "Kaldır",
    title: (count) => `${count} içerik kaldırılsın mı?`,
    body: "Seçtiğiniz içerikler herkese “bir moderatör tarafından kaldırıldı” olarak görünecek ve yazarlarına bildirim gidecek. Bu işlem geri alınamaz.",
  },
  dismiss: {
    button: "Reddet",
    title: (count) => `${count} öğenin bildirimleri reddedilsin mi?`,
    body: "Seçtiğiniz içerikler görünür kalacak ve açık kuyruktan çıkacak. Yeni bir bildirim gelirse öğe yeniden açılır.",
  },
};

type Props = {
  /** Ekrana yüklenmiş açık öğe sayısı ve bunlardan seçilenler. */
  total: number;
  selected: number;
  busy: boolean;
  onSelectAll: (checked: boolean) => void;
  onDecide: (action: BulkAction) => void;
};

/** Toplu karar: yalnızca ekrana yüklenmiş açık öğeler; önce onay istenir. */
export function BulkDecision({ total, selected, busy, onSelectAll, onDecide }: Props) {
  const [asking, setAsking] = useState<BulkAction | null>(null);
  const texts = asking && TEXTS[asking];

  return (
    <Box role="group" aria-label="Toplu karar" sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 1 }}>
      <FormControlLabel
        label="Görünenlerin hepsini seç"
        sx={touch}
        disabled={busy}
        control={
          <Checkbox
            checked={selected === total}
            indeterminate={selected > 0 && selected < total}
            onChange={(_, checked) => onSelectAll(checked)}
          />
        }
      />
      {selected > 0 && (
        <>
          <Typography variant="body2" role="status">
            {busy ? "Seçilenler işleniyor…" : `${selected} öğe seçildi`}
          </Typography>
          <Button color="error" variant="contained" disabled={busy} onClick={() => setAsking("remove")} sx={touch}>
            Kaldır
          </Button>
          <Button variant="outlined" disabled={busy} onClick={() => setAsking("dismiss")} sx={touch}>
            Reddet
          </Button>
        </>
      )}
      {asking && texts && (
        <Dialog open fullWidth onClose={() => setAsking(null)} aria-labelledby="bulk-decision-title">
          <DialogTitle id="bulk-decision-title">{texts.title(selected)}</DialogTitle>
          <DialogContent>
            <DialogContentText>{texts.body}</DialogContentText>
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setAsking(null)}>Vazgeç</Button>
            <Button
              color={asking === "remove" ? "error" : "primary"}
              variant="contained"
              onClick={() => {
                setAsking(null);
                onDecide(asking);
              }}
            >
              {texts.button}
            </Button>
          </DialogActions>
        </Dialog>
      )}
    </Box>
  );
}
