import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  FormControlLabel,
  FormLabel,
  MenuItem,
  Radio,
  RadioGroup,
  Stack,
  TextField,
} from "@mui/material";
import { useEffect, useState } from "react";

import type { Community, StudyGroupCreate, StudyGroupVisibility } from "../api";

interface CreateGroupDialogProps {
  open: boolean;
  communities: readonly Community[];
  defaultCommunityId: number | null;
  isSubmitting: boolean;
  submitError?: string | null;
  onClose: () => void;
  onSubmit: (payload: StudyGroupCreate) => Promise<void> | void;
}

const NAME_MAX = 100;
const DESCRIPTION_MAX = 1000;

export function CreateGroupDialog({
  open,
  communities,
  defaultCommunityId,
  isSubmitting,
  submitError,
  onClose,
  onSubmit,
}: CreateGroupDialogProps) {
  const [communityId, setCommunityId] = useState<string>("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [visibility, setVisibility] = useState<StudyGroupVisibility>("public");
  const [fieldErrors, setFieldErrors] = useState<{
    community?: string;
    name?: string;
    description?: string;
  }>({});

  useEffect(() => {
    if (!open) return;
    const initialCommunity =
      defaultCommunityId ?? communities[0]?.id ?? null;
    setCommunityId(initialCommunity ? String(initialCommunity) : "");
    setName("");
    setDescription("");
    setVisibility("public");
    setFieldErrors({});
  }, [open, defaultCommunityId, communities]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedName = name.trim();
    const trimmedDescription = description.trim();
    const parsedCommunityId = Number(communityId);
    const nextErrors: {
      community?: string;
      name?: string;
      description?: string;
    } = {};

    if (!Number.isInteger(parsedCommunityId) || parsedCommunityId <= 0) {
      nextErrors.community = "Lütfen bir topluluk seçin.";
    }
    if (trimmedName.length === 0) {
      nextErrors.name = "Grup adı zorunludur.";
    } else if (trimmedName.length > NAME_MAX) {
      nextErrors.name = `Grup adı en fazla ${NAME_MAX} karakter olabilir.`;
    }
    if (trimmedDescription.length > DESCRIPTION_MAX) {
      nextErrors.description = `Açıklama en fazla ${DESCRIPTION_MAX} karakter olabilir.`;
    }

    setFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    await onSubmit({
      community_id: parsedCommunityId,
      name: trimmedName,
      description: trimmedDescription,
      visibility,
    });
  }

  return (
    <Dialog
      open={open}
      onClose={isSubmitting ? undefined : onClose}
      fullWidth
      maxWidth="sm"
    >
      <form onSubmit={handleSubmit} noValidate>
        <DialogTitle>Yeni çalışma grubu oluştur</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {submitError ? <Alert severity="error">{submitError}</Alert> : null}

            <TextField
              select
              label="Topluluk"
              value={communityId}
              onChange={(event) => setCommunityId(event.target.value)}
              error={Boolean(fieldErrors.community)}
              helperText={fieldErrors.community}
              fullWidth
              required
              disabled={isSubmitting || communities.length === 0}
            >
              {communities.map((community) => (
                <MenuItem key={community.id} value={String(community.id)}>
                  {community.code} — {community.name}
                </MenuItem>
              ))}
            </TextField>

            <TextField
              label="Grup adı"
              value={name}
              onChange={(event) => setName(event.target.value)}
              error={Boolean(fieldErrors.name)}
              helperText={fieldErrors.name}
              inputProps={{ maxLength: NAME_MAX }}
              fullWidth
              required
              disabled={isSubmitting}
            />

            <TextField
              label="Açıklama"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              error={Boolean(fieldErrors.description)}
              helperText={fieldErrors.description}
              inputProps={{ maxLength: DESCRIPTION_MAX }}
              multiline
              minRows={2}
              fullWidth
              disabled={isSubmitting}
            />

            <FormControl disabled={isSubmitting}>
              <FormLabel id="create-group-visibility-label">Görünürlük</FormLabel>
              <RadioGroup
                aria-labelledby="create-group-visibility-label"
                value={visibility}
                onChange={(event) =>
                  setVisibility(event.target.value as StudyGroupVisibility)
                }
              >
                <FormControlLabel
                  value="public"
                  control={<Radio />}
                  label="Açık (topluluk üyeleri doğrudan katılabilir)"
                />
                <FormControlLabel
                  value="private"
                  control={<Radio />}
                  label="Özel (katılma isteği veya davet gerekir)"
                />
              </RadioGroup>
            </FormControl>
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button type="button" onClick={onClose} disabled={isSubmitting}>
            İptal
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={isSubmitting || communities.length === 0}
          >
            {isSubmitting ? "Oluşturuluyor…" : "Grubu oluştur"}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
