import { Menu, MenuItem } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import { COMPOSE_ACTIONS } from "./navItems";

/** "+" / "Oluştur" düğmesinin açtığı menü: İlan ver, Etkinlik oluştur, Dilekçe yaz. */
export function ComposeMenu({
  anchorEl,
  onClose,
}: {
  anchorEl: HTMLElement | null;
  onClose: () => void;
}) {
  return (
    <Menu
      anchorEl={anchorEl}
      open={anchorEl !== null}
      onClose={onClose}
      anchorOrigin={{ vertical: "top", horizontal: "center" }}
      transformOrigin={{ vertical: "bottom", horizontal: "center" }}
    >
      {COMPOSE_ACTIONS.map((action) => (
        <MenuItem key={action.to} component={RouterLink} to={action.to} onClick={onClose} sx={{ minHeight: 44 }}>
          {action.label}
        </MenuItem>
      ))}
    </Menu>
  );
}
