import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControl,
  FormControlLabel,
  FormLabel,
  Radio,
  RadioGroup,
} from "@mui/material";

import { useThemePreference, type DarkVariant, type ThemeMode } from "../themePreference";

const MODES: { value: ThemeMode; label: string }[] = [
  { value: "light", label: "Kapalı" },
  { value: "dark", label: "Açık" },
  { value: "system", label: "Cihaz ayarını kullan" },
];

const VARIANTS: { value: DarkVariant; label: string }[] = [
  { value: "dim", label: "Lacivert" },
  { value: "dark", label: "Siyah" },
];

/** X'teki "Görünüm" gibi koyu mod ve koyu tema seçimi (#363). Seçim hemen uygulanır. */
export function AppearanceDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { preference, setPreference } = useThemePreference();

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="xs" aria-labelledby="appearance-title">
      <DialogTitle id="appearance-title" sx={{ textAlign: "center", fontWeight: 700 }}>
        Görünüm
      </DialogTitle>
      <DialogContent>
        <FormControl>
          <FormLabel id="appearance-mode">Koyu mod</FormLabel>
          <RadioGroup
            aria-labelledby="appearance-mode"
            value={preference.mode}
            onChange={(event) =>
              setPreference({ ...preference, mode: event.target.value as ThemeMode })
            }
          >
            {MODES.map(({ value, label }) => (
              <FormControlLabel key={value} value={value} control={<Radio />} label={label} />
            ))}
          </RadioGroup>
        </FormControl>
        <Divider sx={{ my: 2 }} />
        <FormControl>
          <FormLabel id="appearance-variant">Koyu tema</FormLabel>
          <RadioGroup
            aria-labelledby="appearance-variant"
            value={preference.darkVariant}
            onChange={(event) =>
              setPreference({ ...preference, darkVariant: event.target.value as DarkVariant })
            }
          >
            {VARIANTS.map(({ value, label }) => (
              <FormControlLabel key={value} value={value} control={<Radio />} label={label} />
            ))}
          </RadioGroup>
        </FormControl>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 3 }}>
        <Button variant="contained" fullWidth onClick={onClose}>
          Tamam
        </Button>
      </DialogActions>
    </Dialog>
  );
}
