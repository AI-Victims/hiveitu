import {
  Alert,
  Box,
  Button,
  FormControl,
  FormControlLabel,
  FormLabel,
  Radio,
  RadioGroup,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { type FormEvent, useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";

import { PETITION_TYPE_LABELS, type PetitionType, useCreatePetition } from "../api";
import { CourseSearchField } from "../components/CourseSearchField";
import {
  LIMITS,
  buildPetitionCreate,
  emptyPetitionForm,
  isCatalogType,
  type PetitionFormErrors,
  type PetitionFormState,
} from "../form";

/** Yeni dilekçe: tür, ders (katalog veya açılmayan ders), gerekçe, başlık ve metin (FR-13). */
export function NewPetitionPage() {
  const navigate = useNavigate();
  const create = useCreatePetition();
  const [form, setForm] = useState<PetitionFormState>(emptyPetitionForm);
  const [errors, setErrors] = useState<PetitionFormErrors>({});

  const update = <K extends keyof PetitionFormState>(key: K, value: PetitionFormState[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const result = buildPetitionCreate(form);
    if (!result.ok) {
      setErrors(result.errors);
      return;
    }
    create.mutate(result.value, {
      onSuccess: () => navigate("..", { relative: "path" }),
    });
  };

  return (
    <Stack
      component="form"
      noValidate
      onSubmit={submit}
      spacing={2}
      sx={{ maxWidth: 720, mx: "auto", width: "100%" }}
    >
      <Typography variant="h5" component="h1">
        Yeni dilekçe
      </Typography>

      <FormControl>
        <FormLabel id="petition-type-label">Dilekçe türü</FormLabel>
        <RadioGroup
          aria-labelledby="petition-type-label"
          value={form.type}
          onChange={(event) => update("type", event.target.value as PetitionType)}
        >
          {(Object.keys(PETITION_TYPE_LABELS) as PetitionType[]).map((type) => (
            <FormControlLabel
              key={type}
              value={type}
              control={<Radio />}
              label={PETITION_TYPE_LABELS[type]}
              sx={{ minHeight: 44 }}
            />
          ))}
        </RadioGroup>
      </FormControl>

      {isCatalogType(form.type) ? (
        <CourseSearchField
          value={form.course}
          onChange={(course) => update("course", course)}
          error={errors.course}
        />
      ) : (
        <Stack spacing={2}>
          <TextField
            label="Ders kodu"
            placeholder="BLG 999E"
            value={form.courseCode}
            onChange={(event) => update("courseCode", event.target.value)}
            error={Boolean(errors.courseCode)}
            helperText={errors.courseCode}
            required
            fullWidth
          />
          <TextField
            label="Ders adı"
            value={form.courseName}
            onChange={(event) => update("courseName", event.target.value)}
            error={Boolean(errors.courseName)}
            helperText={errors.courseName}
            slotProps={{ htmlInput: { maxLength: LIMITS.courseName } }}
            required
            fullWidth
          />
        </Stack>
      )}

      <TextField
        label="Gerekçe"
        value={form.reason}
        onChange={(event) => update("reason", event.target.value)}
        helperText="Yapay zekâ taslağı bu gerekçeyle yazılır."
        slotProps={{ htmlInput: { maxLength: LIMITS.reason } }}
        multiline
        minRows={2}
        fullWidth
      />

      <TextField
        label="Başlık"
        value={form.title}
        onChange={(event) => update("title", event.target.value)}
        error={Boolean(errors.title)}
        helperText={errors.title}
        slotProps={{ htmlInput: { maxLength: LIMITS.title } }}
        required
        fullWidth
      />

      <TextField
        label="Dilekçe metni"
        value={form.body}
        onChange={(event) => update("body", event.target.value)}
        error={Boolean(errors.body)}
        helperText={errors.body}
        slotProps={{ htmlInput: { maxLength: LIMITS.body } }}
        multiline
        minRows={6}
        required
        fullWidth
      />

      {create.error && <Alert severity="error">{create.error.message}</Alert>}

      <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", flexWrap: "wrap" }}>
        <Button component={RouterLink} to=".." relative="path" sx={{ minHeight: 44 }}>
          Vazgeç
        </Button>
        <Button type="submit" variant="contained" disabled={create.isPending} sx={{ minHeight: 44 }}>
          Yayımla
        </Button>
      </Box>
    </Stack>
  );
}
