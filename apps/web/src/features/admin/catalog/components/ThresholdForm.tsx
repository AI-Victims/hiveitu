import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { type FormEvent, useState } from "react";

import { type Threshold, type ThresholdSource, THRESHOLD_MAX, THRESHOLD_MIN, useSetThreshold } from "../api";
import { errorMessage } from "../errors";

const SOURCE_LABELS: Record<ThresholdSource, string> = {
  admin: "Yönetici",
  config: "Sunucu ayarı",
  unset: "Belirlenmemiş",
};

const RANGE_MESSAGE = `${THRESHOLD_MIN} ile ${THRESHOLD_MAX} arasında bir tamsayı girin.`;

function parse(value: string): number | null {
  if (!/^\d+$/.test(value.trim())) return null;
  const n = Number(value);
  return n >= THRESHOLD_MIN && n <= THRESHOLD_MAX ? n : null;
}

export function ThresholdForm({ current }: { current: Threshold }) {
  const setThreshold = useSetThreshold();
  const [value, setValue] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [saved, setSaved] = useState<string | null>(null);

  const next = parse(value);
  const invalid = value.trim() !== "" && next === null;

  function send(threshold: number) {
    setConfirming(false);
    setSaved(null);
    setThreshold.mutate(threshold, {
      onSuccess: (result) => {
        const opened = result.opened_communities > 0 ? ` ${result.opened_communities} topluluk açıldı.` : "";
        setSaved(`Eşik ${threshold} olarak kaydedildi.${opened}`);
        setValue("");
      },
    });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (next === null || setThreshold.isPending) return;
    // Eşik düşerse ya da ilk kez belirlenirse eşiği geçmiş dilekçelerin toplulukları hemen açılır.
    if (current.threshold === null || next < current.threshold) setConfirming(true);
    else send(next);
  }

  return (
    <Stack component="form" spacing={2} onSubmit={submit} noValidate sx={{ minWidth: 0 }}>
      <Typography variant="body2" color="text.secondary">
        Bir ders dilekçesi bu kadar imzaya ulaşınca dersin topluluğu açılır.
      </Typography>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Typography variant="body2">Mevcut eşik:</Typography>
        <Typography variant="body2" fontWeight="bold">
          {current.threshold ?? "—"}
        </Typography>
      </Stack>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Typography variant="body2">Kaynak:</Typography>
        <Typography variant="body2" fontWeight="bold">
          {SOURCE_LABELS[current.source]}
        </Typography>
      </Stack>
      <TextField
        type="number"
        label="Yeni eşik"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        error={invalid}
        helperText={invalid ? RANGE_MESSAGE : "Yönetici değeri kaydedildikten sonra sunucu ayarına geri dönülemez."}
        slotProps={{ htmlInput: { min: THRESHOLD_MIN, max: THRESHOLD_MAX, step: 1, inputMode: "numeric" } }}
        sx={{ maxWidth: 240 }}
      />
      <Button
        type="submit"
        variant="contained"
        disabled={next === null || setThreshold.isPending}
        sx={{ alignSelf: "flex-start", minHeight: 44 }}
      >
        Kaydet
      </Button>
      {saved && <Alert severity="success">{saved}</Alert>}
      {setThreshold.isError && <Alert severity="error">{errorMessage(setThreshold.error)}</Alert>}
      <Dialog open={confirming} onClose={() => setConfirming(false)} aria-labelledby="threshold-confirm-title">
        <DialogTitle id="threshold-confirm-title">Eşik kaydedilsin mi?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Yeni eşik mevcut eşikten düşük ya da ilk kez belirleniyor. Eşiği geçmiş ders dilekçelerinin
            toplulukları hemen açılır; bu geri alınamaz.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirming(false)}>Vazgeç</Button>
          <Button variant="contained" onClick={() => next !== null && send(next)}>
            Onayla
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
