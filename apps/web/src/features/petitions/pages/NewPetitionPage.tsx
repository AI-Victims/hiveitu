import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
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
import { Link as RouterLink, useNavigate, useSearchParams } from "react-router-dom";

import {
  PETITION_TYPE_LABELS,
  type PetitionType,
  useCreatePetition,
  usePetitionDraft,
} from "../api";
import { AiQuotaLine } from "../components/AiQuotaLine";
import { CourseSearchField } from "../components/CourseSearchField";
import { ExistingPetitionNotice, ExistingUnofferedNotice } from "../components/ExistingPetitionNotice";
import {
  LIMITS,
  apiFeedback,
  applyDraft,
  buildDraftInput,
  buildPetitionCreate,
  initialPetitionForm,
  isCatalogType,
  validCourseCode,
  type PetitionFormErrors,
  type PetitionFormState,
} from "../form";
import { petitionDetailPath, usePetitionsBasePath } from "../paths";

/** Yeni dilekçe: tür, ders (katalog veya açılmayan ders), gerekçe, başlık ve metin (FR-13). */
export function NewPetitionPage() {
  const navigate = useNavigate();
  const basePath = usePetitionsBasePath();
  const create = useCreatePetition();
  const draft = usePetitionDraft();
  const [searchParams] = useSearchParams();
  const [form, setForm] = useState<PetitionFormState>(() =>
    initialPetitionForm(searchParams.get("type")),
  );
  const [localErrors, setLocalErrors] = useState<PetitionFormErrors>({});

  const draftFeedback = apiFeedback(draft.error, form.type);
  const createFeedback = apiFeedback(create.error, form.type);
  const errors: PetitionFormErrors = {
    ...draftFeedback?.fields,
    ...createFeedback?.fields,
    ...localErrors,
  };
  const unofferedCode = isCatalogType(form.type) ? null : validCourseCode(form.courseCode);
  const busy = draft.isPending || create.isPending;

  const update = <K extends keyof PetitionFormState>(key: K, value: PetitionFormState[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
    setLocalErrors((current) => ({ ...current, [key]: undefined }));
    if (draft.error) draft.reset();
    if (create.error) create.reset();
  };

  const requestDraft = () => {
    const result = buildDraftInput(form);
    if (!result.ok) {
      setLocalErrors(result.errors);
      return;
    }
    setLocalErrors({});
    draft.mutate(result.value, {
      onSuccess: (value) => setForm((current) => applyDraft(current, value)),
    });
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const result = buildPetitionCreate(form);
    if (!result.ok) {
      setLocalErrors(result.errors);
      return;
    }
    setLocalErrors({});
    create.mutate(result.value, {
      onSuccess: (created) => navigate(petitionDetailPath(basePath, created.id)),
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
      {isCatalogType(form.type) && form.course && (
        <ExistingPetitionNotice type={form.type} courseId={form.course.id} />
      )}
      {unofferedCode && <ExistingUnofferedNotice courseCode={unofferedCode} />}

      <TextField
        label="Gerekçe"
        value={form.reason}
        onChange={(event) => update("reason", event.target.value)}
        error={Boolean(errors.reason)}
        helperText={errors.reason ?? "Yapay zekâ taslağı bu gerekçeyle yazılır."}
        slotProps={{ htmlInput: { maxLength: LIMITS.reason } }}
        multiline
        minRows={2}
        fullWidth
      />

      <Box>
        <Button
          variant="outlined"
          onClick={requestDraft}
          disabled={busy}
          startIcon={
            draft.isPending ? <CircularProgress size="1em" color="inherit" /> : <AutoAwesomeIcon />
          }
          sx={{ minHeight: 44 }}
        >
          {draft.isPending ? "Taslak hazırlanıyor…" : "AI ile taslak oluştur"}
        </Button>
        <AiQuotaLine />
        {draft.isPending && (
          <Typography variant="body2" color="text.secondary" role="status" sx={{ mt: 1 }}>
            Taslak hazırlanıyor; bu işlem bir dakika kadar sürebilir. Sayfadan ayrılmayın.
          </Typography>
        )}
        {draft.isSuccess && (
          <Alert severity="success" sx={{ mt: 1 }}>
            Taslak aşağıya yazıldı. Yayımlamadan önce düzenleyebilirsiniz.
          </Alert>
        )}
        {draftFeedback?.message && (
          <Alert severity={draftFeedback.manualFallback ? "info" : "error"} sx={{ mt: 1 }}>
            {draftFeedback.message}
          </Alert>
        )}
      </Box>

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

      {createFeedback?.message && <Alert severity="error">{createFeedback.message}</Alert>}

      <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end", flexWrap: "wrap" }}>
        <Button component={RouterLink} to={basePath} sx={{ minHeight: 44 }}>
          Vazgeç
        </Button>
        <Button type="submit" variant="contained" disabled={busy} sx={{ minHeight: 44 }}>
          Yayımla
        </Button>
      </Box>
    </Stack>
  );
}
