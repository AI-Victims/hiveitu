import { Alert, Box, Button, Chip, FormControlLabel, Paper, Stack, Switch, Typography } from "@mui/material";

import { type AdminUser, useSetDemo } from "../api";
import { errorMessage } from "../errors";
import { ROLE_LABELS, ROLE_ORDER, wrapText } from "./common";

interface Props {
  user: AdminUser;
  isSelf: boolean;
  onEditRoles: () => void;
  onChangeStatus: () => void;
}

export function UserRow({ user, isSelf, onEditRoles, onChangeStatus }: Props) {
  const demo = useSetDemo();
  const roles = ROLE_ORDER.filter((role) => user.roles.includes(role));
  const suspended = user.status === "suspended";

  return (
    <Paper component="li" variant="outlined" aria-label={user.full_name} sx={{ p: 2 }}>
      <Stack spacing={1}>
        <Box>
          <Typography variant="subtitle1" component="h2" sx={wrapText}>
            {user.full_name}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={wrapText}>
            {user.email}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap" }}>
          <Chip size="small" color={suspended ? "error" : "success"} label={suspended ? "Askıda" : "Etkin"} />
          {isSelf && <Chip size="small" color="primary" label="Siz" />}
          {!user.email_verified && <Chip size="small" color="warning" label="E-posta doğrulanmamış" />}
          {user.is_demo && <Chip size="small" variant="outlined" label="Demo" />}
          {roles.map((role) => (
            <Chip key={role} size="small" variant="outlined" label={ROLE_LABELS[role]} />
          ))}
        </Stack>
        <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
          <Button size="small" variant="outlined" onClick={onEditRoles} disabled={!user.email_verified}>
            Rolleri düzenle
          </Button>
          {!isSelf && (
            <Button size="small" variant="outlined" color={suspended ? "primary" : "error"} onClick={onChangeStatus}>
              {suspended ? "Etkinleştir" : "Askıya al"}
            </Button>
          )}
          <FormControlLabel
            label="Demo hesabı"
            control={
              <Switch
                checked={user.is_demo}
                disabled={demo.isPending}
                onChange={(event) => demo.mutate({ userId: user.id, value: event.target.checked })}
                slotProps={{ input: { role: "switch" } }}
              />
            }
          />
        </Stack>
        {!user.email_verified && (
          <Typography variant="caption" color="text.secondary">
            Rol vermek için kullanıcının e-postasını doğrulaması gerekir.
          </Typography>
        )}
        {demo.isError && <Alert severity="error">{errorMessage(demo.error)}</Alert>}
      </Stack>
    </Paper>
  );
}
