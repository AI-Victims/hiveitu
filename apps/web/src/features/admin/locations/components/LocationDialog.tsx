import { Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, Stack, TextField } from "@mui/material";
import { type FormEvent, useState } from "react";

import { errorMessage } from "../../common/errors";
import { useCreateLocation, useUpdateLocation } from "../api";
import {
  CATEGORIES,
  CATEGORY_LABELS,
  CODE_MAX,
  EMPTY_FORM,
  type Location,
  type LocationForm,
  NAME_MAX,
  RADIUS_MAX,
  RADIUS_MIN,
  changedFields,
  toForm,
  validate,
} from "../validation";

interface Props {
  /** Verilirse düzenleme, verilmezse ekleme. */
  location?: Location;
  onClose: () => void;
  onSaved: (message: string) => void;
}

export function LocationDialog({ location, onClose, onSaved }: Props) {
  const editing = location !== undefined;
  const create = useCreateLocation();
  const update = useUpdateLocation();
  const mutation = editing ? update : create;
  const [form, setForm] = useState<LocationForm>(() => (location ? toForm(location) : EMPTY_FORM));

  const { errors, payload } = validate(form);
  const changes = location && payload ? changedFields(location, payload) : null;
  const canSave = payload !== null && (!editing || Object.keys(changes ?? {}).length > 0) && !mutation.isPending;

  const set = (key: keyof LocationForm) => (event: { target: { value: string } }) =>
    setForm((current) => ({ ...current, [key]: event.target.value }));

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!canSave || payload === null) return;
    if (location && changes) {
      update.mutate(
        { id: location.id, body: changes },
        { onSuccess: (saved) => onSaved(`“${saved.name}” güncellendi.`) },
      );
    } else {
      create.mutate(payload, { onSuccess: (saved) => onSaved(`“${saved.name}” eklendi.`) });
    }
  }

  const title = editing ? "Kampüs noktasını düzenle" : "Kampüs noktası ekle";

  return (
    <Dialog open fullWidth maxWidth="sm" onClose={onClose} aria-labelledby="location-dialog-title">
      <form onSubmit={submit} noValidate>
        <DialogTitle id="location-dialog-title">{title}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1, minWidth: 0 }}>
            {mutation.isError && <Alert severity="error">{errorMessage(mutation.error)}</Alert>}
            <TextField
              label="Kısa ad (kod)"
              value={form.code}
              onChange={set("code")}
              disabled={editing}
              error={Boolean(errors.code)}
              helperText={errors.code ?? (editing ? "Kısa ad sonradan değiştirilemez." : "Ör. merkez-yemekhane")}
              slotProps={{ htmlInput: { maxLength: CODE_MAX, autoCapitalize: "none", spellCheck: false } }}
              required
              fullWidth
            />
            <TextField
              label="Ad"
              value={form.name}
              onChange={set("name")}
              error={Boolean(errors.name)}
              helperText={errors.name}
              slotProps={{ htmlInput: { maxLength: NAME_MAX } }}
              required
              fullWidth
            />
            <TextField
              select
              label="Kategori"
              value={form.category}
              onChange={set("category")}
              slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
              required
              fullWidth
            >
              <option value="" disabled>
                Seçin
              </option>
              {CATEGORIES.map((category) => (
                <option key={category} value={category}>
                  {CATEGORY_LABELS[category]}
                </option>
              ))}
            </TextField>
            <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
              <TextField
                label="Enlem"
                value={form.latitude}
                onChange={set("latitude")}
                error={Boolean(errors.latitude)}
                helperText={errors.latitude ?? "Ör. 41.1045"}
                slotProps={{ htmlInput: { inputMode: "decimal" } }}
                required
                fullWidth
              />
              <TextField
                label="Boylam"
                value={form.longitude}
                onChange={set("longitude")}
                error={Boolean(errors.longitude)}
                helperText={errors.longitude ?? "Ör. 29.0228"}
                slotProps={{ htmlInput: { inputMode: "decimal" } }}
                required
                fullWidth
              />
            </Stack>
            <TextField
              label="Check-in yarıçapı (m)"
              value={form.radius}
              onChange={set("radius")}
              error={Boolean(errors.radius)}
              helperText={errors.radius ?? `${RADIUS_MIN}–${RADIUS_MAX} metre`}
              slotProps={{ htmlInput: { inputMode: "numeric" } }}
              required
              fullWidth
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose} disabled={mutation.isPending}>
            Vazgeç
          </Button>
          <Button type="submit" variant="contained" disabled={!canSave}>
            Kaydet
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
