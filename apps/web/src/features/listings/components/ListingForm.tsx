import { Alert, Button, CircularProgress, MenuItem, Stack, TextField } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import {
  CAPACITY_MAX,
  CAPACITY_MIN,
  CATEGORY_OPTIONS,
  DESCRIPTION_MAX,
  PLACE_MAX,
  TITLE_MAX,
  validateListingForm,
  type ListingCategory,
  type ListingFormErrors,
  type ListingFormValues,
} from "../form";

interface ListingFormProps {
  mode: "create" | "edit";
  initialValues: ListingFormValues;
  minCapacity?: number;
  submitting: boolean;
  serverError: string;
  cancelTo: string;
  onSubmit: (values: ListingFormValues) => void | Promise<void>;
}

export function ListingForm({
  mode,
  initialValues,
  minCapacity,
  submitting,
  serverError,
  cancelTo,
  onSubmit,
}: ListingFormProps) {
  const [values, setValues] = useState<ListingFormValues>(initialValues);
  const [errors, setErrors] = useState<ListingFormErrors>({});

  function updateField<K extends keyof ListingFormValues>(field: K, value: ListingFormValues[K]) {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => {
      if (!current[field]) {
        return current;
      }
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validateListingForm(values, { minCapacity });
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }
    await onSubmit(values);
  }

  const effectiveMinCapacity = minCapacity !== undefined ? Math.max(CAPACITY_MIN, minCapacity) : CAPACITY_MIN;

  return (
    <Stack component="form" spacing={2} onSubmit={handleSubmit} noValidate>
      {serverError ? <Alert severity="error">{serverError}</Alert> : null}

      <TextField
        id="listing-category"
        select
        label="Kategori"
        value={values.category}
        onChange={(event) => updateField("category", event.target.value as ListingCategory | "")}
        error={Boolean(errors.category)}
        helperText={errors.category}
        fullWidth
        required
      >
        {CATEGORY_OPTIONS.map((option) => (
          <MenuItem key={option.value} value={option.value}>
            {option.label}
          </MenuItem>
        ))}
      </TextField>

      <TextField
        id="listing-title"
        label="Başlık"
        value={values.title}
        onChange={(event) => updateField("title", event.target.value)}
        error={Boolean(errors.title)}
        helperText={errors.title ?? `En fazla ${TITLE_MAX} karakter.`}
        slotProps={{ htmlInput: { maxLength: TITLE_MAX } }}
        fullWidth
        required
      />

      <TextField
        id="listing-place"
        label="Yer"
        placeholder="Örn. İTÜ Stadyumu veya Merkez Kütüphane önü"
        value={values.place}
        onChange={(event) => updateField("place", event.target.value)}
        error={Boolean(errors.place)}
        helperText={errors.place ?? `En fazla ${PLACE_MAX} karakter.`}
        slotProps={{ htmlInput: { maxLength: PLACE_MAX } }}
        fullWidth
        required
      />

      <TextField
        id="listing-starts-at"
        label="Başlangıç tarihi ve saati"
        type="datetime-local"
        value={values.startsAt}
        onChange={(event) => updateField("startsAt", event.target.value)}
        error={Boolean(errors.startsAt)}
        helperText={errors.startsAt}
        slotProps={{ inputLabel: { shrink: true } }}
        fullWidth
        required
      />

      <TextField
        id="listing-capacity"
        label="Kapasite (katılımcı sayısı)"
        type="number"
        value={values.capacity}
        onChange={(event) => updateField("capacity", event.target.value)}
        error={Boolean(errors.capacity)}
        helperText={
          errors.capacity ??
          `İlanı açan kişi hariç ${effectiveMinCapacity}–${CAPACITY_MAX} arası katılımcı.`
        }
        slotProps={{
          htmlInput: {
            min: effectiveMinCapacity,
            max: CAPACITY_MAX,
            step: 1,
          },
        }}
        fullWidth
        required
      />

      <TextField
        id="listing-description"
        label="Açıklama"
        multiline
        minRows={3}
        value={values.description}
        onChange={(event) => updateField("description", event.target.value)}
        error={Boolean(errors.description)}
        helperText={
          errors.description ?? `İsteğe bağlı. En fazla ${DESCRIPTION_MAX} karakter.`
        }
        slotProps={{ htmlInput: { maxLength: DESCRIPTION_MAX } }}
        fullWidth
      />

      <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
        <Button type="submit" variant="contained" size="large" disabled={submitting}>
          {submitting ? (
            <CircularProgress size={22} color="inherit" />
          ) : mode === "create" ? (
            "İlanı yayımla"
          ) : (
            "Değişiklikleri kaydet"
          )}
        </Button>
        <Button component={RouterLink} to={cancelTo} variant="outlined" disabled={submitting}>
          Vazgeç
        </Button>
      </Stack>
    </Stack>
  );
}
