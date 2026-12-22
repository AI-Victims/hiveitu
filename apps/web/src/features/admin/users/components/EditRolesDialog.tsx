import {
  Alert,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  FormGroup,
  FormHelperText,
  Typography,
} from "@mui/material";
import { useState } from "react";

import { type AdminUser, type Role, useSetRoles } from "../api";
import { errorMessage } from "../errors";
import { ROLE_LABELS, ROLE_ORDER, isRole } from "./common";

/** `club_representative` kulüp temsilcilerinden gelir (#218); burada yalnızca gösterilir. */
const EDITABLE: Role[] = ["student", "community_moderator", "admin"];

interface Props {
  user: AdminUser;
  isSelf: boolean;
  onClose: () => void;
}

export function EditRolesDialog({ user, isSelf, onClose }: Props) {
  const [roles, setRoles] = useState<Set<Role>>(() => new Set(user.roles.filter(isRole)));
  const mutation = useSetRoles();
  const empty = roles.size === 0;
  // Rol kaldırılınca topluluk atamaları silinmez; rol geri gelince yeniden etkin olur.
  const moderatorAdded = roles.has("community_moderator") && !user.roles.includes("community_moderator");

  const toggle = (role: Role) =>
    setRoles((current) => {
      const next = new Set(current);
      if (next.has(role)) next.delete(role);
      else next.add(role);
      return next;
    });

  const save = () =>
    mutation.mutate(
      { userId: user.id, value: ROLE_ORDER.filter((role) => roles.has(role)) },
      { onSuccess: onClose },
    );

  return (
    <Dialog open onClose={onClose} aria-labelledby="edit-roles-title" fullWidth maxWidth="xs">
      <DialogTitle id="edit-roles-title">Rolleri düzenle</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" gutterBottom sx={{ overflowWrap: "anywhere" }}>
          {user.full_name} · {user.email}
        </Typography>
        <FormGroup>
          {EDITABLE.map((role) => (
            <FormControlLabel
              key={role}
              label={ROLE_LABELS[role]}
              control={
                <Checkbox
                  checked={roles.has(role)}
                  onChange={() => toggle(role)}
                  disabled={mutation.isPending || (isSelf && role === "admin")}
                />
              }
            />
          ))}
          <FormHelperText sx={{ mt: 0, mb: 1 }}>
            Topluluğa atama, topluluk sayfasındaki Üyeler bölümünden yapılır.
          </FormHelperText>
          <FormControlLabel
            label={ROLE_LABELS.club_representative}
            control={<Checkbox checked={roles.has("club_representative")} disabled />}
          />
          <FormHelperText sx={{ mt: 0 }}>Kulüp temsilciliği kulüp ekranından yönetilir.</FormHelperText>
        </FormGroup>
        {moderatorAdded && (
          <Alert severity="info" sx={{ mt: 2 }}>
            Kullanıcının önceki topluluk atamaları varsa bunlar yeniden etkin olur.
          </Alert>
        )}
        {empty && (
          <Alert severity="warning" sx={{ mt: 2 }}>
            En az bir rol seçilmeli.
          </Alert>
        )}
        {mutation.isError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {errorMessage(mutation.error)}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={mutation.isPending}>
          Vazgeç
        </Button>
        <Button variant="contained" onClick={save} disabled={empty || mutation.isPending}>
          Kaydet
        </Button>
      </DialogActions>
    </Dialog>
  );
}
