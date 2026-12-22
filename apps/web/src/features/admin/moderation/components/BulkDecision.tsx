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

export type BulkProgress = { finished: number; total: number };

type Props = {
  /** Ekrana yüklenmiş açık öğe sayısı ve bunlardan seçilenler. */
  total: number;
  selected: number;
  /** Tek öğelik bir karar sürüyor. */
  busy: boolean;
  progress: BulkProgress | null;
  onSelectAll: (checked: boolean) => void;
  onDecide: (action: BulkAction) => void;
};

/** Toplu karar: yalnızca ekrana yüklenmiş açık öğeler; önce onay istenir. */
export function BulkDecision({ total, selected, busy, progress, onSelectAll, onDecide }: Props) {
  const [asking, setAsking] = useState<BulkAction | null>(null);
  const texts = asking && TEXTS[asking];
  const locked = busy || progress !== null;

  return (
    <Box role="group" aria-label="Toplu karar" sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 1 }}>
      <FormControlLabel
        label="Görünenlerin hepsini seç"
        sx={touch}
        disabled={locked}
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
            {progress ? `İşleniyor: ${progress.finished} / ${progress.total}` : `${selected} öğe seçildi`}
          </Typography>
          <Button color="error" variant="contained" disabled={locked} onClick={() => setAsking("remove")} sx={touch}>
            Kaldır
          </Button>
          <Button variant="outlined" disabled={locked} onClick={() => setAsking("dismiss")} sx={touch}>
            Reddet
          </Button>
          <Button color="inherit" disabled={locked} onClick={() => onSelectAll(false)} sx={touch}>
            Seçimi temizle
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
            <Button onClick={() => setAsking(null)} sx={touch}>Vazgeç</Button>
            <Button
              color={asking === "remove" ? "error" : "primary"}
              variant="contained"
              sx={touch}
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
