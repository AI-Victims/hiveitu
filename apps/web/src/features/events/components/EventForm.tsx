import { Alert, Button, Stack, TextField } from "@mui/material";
import { useRef, useState, type FormEvent } from "react";
import { Link as RouterLink } from "react-router-dom";

import {
  DESCRIPTION_MAX,
  MAX_DATETIME_LOCAL,
  TITLE_MAX,
  validateEventForm,
  type EventFormErrors,
  type EventFormValues,
} from "../form";
import type { ClubOut, LocationOut } from "../types";

type EventFormProps = {
  initialValues: EventFormValues;
  locations: LocationOut[];
  submitting: boolean;
  serverError: string;
  cancelTo: string;
  onSubmit: (values: EventFormValues) => Promise<void>;
} & (
  | { mode: "create"; clubs: ClubOut[] }
  | { mode: "edit"; clubName: string }
);

export function EventForm(props: EventFormProps) {
  const { initialValues, locations, submitting, serverError, cancelTo, onSubmit } = props;
  const [values, setValues] = useState<EventFormValues>(initialValues);
  const [errors, setErrors] = useState<EventFormErrors>({});
  // `isPending` bir sonraki render'a kadar güncellenmez; çift tıklamayı ref ile engelle.
  const inFlight = useRef(false);

  function updateField<K extends keyof EventFormValues>(field: K, value: EventFormValues[K]) {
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

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current || submitting) {
      return;
    }
    const nextErrors = validateEventForm(values, { requireClub: props.mode === "create" });
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }
    inFlight.current = true;
    try {
      await onSubmit(values);
    } finally {
      inFlight.current = false;
    }
  }

  return (
    <Stack component="form" spacing={2} onSubmit={handleSubmit} noValidate>
      {serverError ? <Alert severity="error">{serverError}</Alert> : null}

      {props.mode === "create" ? (
        <TextField
          id="event-club"
          select
          label="Kulüp"
          value={values.clubId}
          onChange={(event) => updateField("clubId", event.target.value)}
          error={Boolean(errors.clubId)}
          helperText={errors.clubId ?? "Yalnızca adına etkinlik açabileceğiniz kulüpler listelenir."}
          slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
          fullWidth
          required
        >
          <option value="">Seçiniz</option>
          {props.clubs.map((club) => (
            <option key={club.id} value={String(club.id)}>
              {club.name}
            </option>
          ))}
        </TextField>
      ) : (
        <TextField
          id="event-club"
          label="Kulüp"
          value={props.clubName}
          helperText="Etkinliğin kulübü değiştirilemez."
          slotProps={{ htmlInput: { readOnly: true } }}
          fullWidth
        />
      )}

      <TextField
        id="event-location"
        select
        label="Lokasyon"
        value={values.locationId}
        onChange={(event) => updateField("locationId", event.target.value)}
        error={Boolean(errors.locationId)}
        helperText={errors.locationId ?? "Haritadaki kampüs noktalarından birini seçin."}
        slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
        fullWidth
        required
      >
        <option value="">Seçiniz</option>
        {locations.map((location) => (
          <option key={location.id} value={String(location.id)}>
            {location.name}
          </option>
        ))}
      </TextField>

      <TextField
        id="event-title"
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
        id="event-description"
        label="Açıklama"
        multiline
        minRows={3}
        value={values.description}
        onChange={(event) => updateField("description", event.target.value)}
        error={Boolean(errors.description)}
        helperText={errors.description ?? `İsteğe bağlı. En fazla ${DESCRIPTION_MAX} karakter.`}
        slotProps={{ htmlInput: { maxLength: DESCRIPTION_MAX } }}
        fullWidth
      />

      <TextField
        id="event-starts-at"
        label="Başlangıç tarihi ve saati"
        type="datetime-local"
        value={values.startsAt}
        onChange={(event) => updateField("startsAt", event.target.value)}
        error={Boolean(errors.startsAt)}
        helperText={errors.startsAt}
        slotProps={{ inputLabel: { shrink: true }, htmlInput: { max: MAX_DATETIME_LOCAL } }}
        fullWidth
        required
      />

      <TextField
        id="event-ends-at"
        label="Bitiş tarihi ve saati"
        type="datetime-local"
        value={values.endsAt}
        onChange={(event) => updateField("endsAt", event.target.value)}
        error={Boolean(errors.endsAt)}
        helperText={errors.endsAt}
        slotProps={{ inputLabel: { shrink: true }, htmlInput: { max: MAX_DATETIME_LOCAL } }}
        fullWidth
        required
      />

      <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={submitting}
          aria-busy={submitting}
        >
          {props.mode === "create" ? "Etkinliği oluştur" : "Değişiklikleri kaydet"}
        </Button>
        <Button component={RouterLink} to={cancelTo} variant="outlined" disabled={submitting}>
          Vazgeç
        </Button>
      </Stack>
    </Stack>
  );
}
