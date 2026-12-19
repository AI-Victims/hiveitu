import { Box, ListItemButton } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import type { NavItem } from "./navItems";

/** Yalnızca ekran okuyucunun okuyacağı metin. */
export const visuallyHidden = {
  position: "absolute",
  width: "1px",
  height: "1px",
  overflow: "hidden",
  clip: "rect(0 0 0 0)",
  whiteSpace: "nowrap",
} as const;

/**
 * Menü bağlantısı (#363): ikon + etiket (+ rozet). Seçiliyken dolu ikon ve kalın yazı.
 * `compactAt` verilirse o kırılımda (ör. tablet genişliğinde sol menü) yalnızca ikon görünür;
 * etiket ekran okuyucu için kalır, rozet ikonun köşesine taşınır.
 */
export function NavLinkItem({
  item,
  active,
  compactAt,
  onClick,
}: {
  item: NavItem;
  active: boolean;
  compactAt?: "md";
  onClick?: () => void;
}) {
  const Icon = (active ? item.navIconActive : item.navIcon) ?? item.navIcon;
  const Badge = item.navBadge;

  return (
    <ListItemButton
      component={RouterLink}
      to={`/${item.path}`}
      onClick={onClick}
      aria-current={active ? "page" : undefined}
      title={compactAt ? item.navLabel : undefined}
      sx={{
        position: "relative",
        minHeight: 44,
        gap: 2.5,
        px: 1.5,
        borderRadius: 9999,
        flexGrow: 0,
        color: "text.primary",
      }}
    >
      {Icon ? <Icon aria-hidden sx={{ fontSize: 28 }} /> : null}
      <Box
        component="span"
        sx={(theme) => ({
          fontSize: 19,
          fontWeight: active ? 700 : 400,
          whiteSpace: "nowrap",
          ...(compactAt ? { [theme.breakpoints.only(compactAt)]: visuallyHidden } : {}),
        })}
      >
        {item.navLabel}
      </Box>
      {Badge ? (
        <Box
          component="span"
          sx={(theme) => ({
            display: "inline-flex",
            ...(compactAt
              ? { [theme.breakpoints.only(compactAt)]: { position: "absolute", top: 2, left: 28 } }
              : {}),
          })}
        >
          <Badge />
        </Box>
      ) : null}
    </ListItemButton>
  );
}
