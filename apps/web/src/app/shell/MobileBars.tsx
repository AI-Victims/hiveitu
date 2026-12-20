import AccountCircleOutlined from "@mui/icons-material/AccountCircleOutlined";
import AddIcon from "@mui/icons-material/Add";
import { Box, ButtonBase, Fab, IconButton, Typography } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { ComposeMenu } from "./ComposeMenu";
import { visuallyHidden } from "./NavLinkItem";
import { isActivePath, type NavItem } from "./navItems";
import { UserAvatar } from "./UserAvatar";

/** Alt sekme çubuğunun yüksekliği; içerik ve "+" düğmesi bunun üstünde kalır. */
export const BOTTOM_TABS_HEIGHT = 56;

/**
 * Dar ekran üst çubuğu (#363, X mobil düzeni): solda avatar (yan menüyü açar), ortada logo.
 */
export function MobileTopBar({
  userName,
  signedIn,
  onOpenMenu,
}: {
  userName: string | undefined;
  signedIn: boolean;
  onOpenMenu: () => void;
}) {
  return (
    <Box
      component="header"
      sx={{
        display: { xs: "flex", md: "none" },
        position: "sticky",
        top: 0,
        zIndex: (theme) => theme.zIndex.appBar,
        alignItems: "center",
        minHeight: 53,
        px: 1,
        bgcolor: "background.default",
        borderBottom: 1,
        borderColor: "divider",
      }}
    >
      <IconButton aria-label="Menüyü aç" onClick={onOpenMenu} sx={{ width: 44, height: 44 }}>
        {signedIn ? <UserAvatar name={userName} size={32} /> : <AccountCircleOutlined aria-hidden />}
      </IconButton>
      <ButtonBase
        component={RouterLink}
        to="/"
        aria-label="HiveITU ana sayfa"
        sx={{ mx: "auto", borderRadius: 9999, px: 1, minHeight: 44 }}
      >
        <Typography component="span" sx={{ fontWeight: 800, fontSize: 20, color: "primary.main" }}>
          HiveITU
        </Typography>
      </ButtonBase>
      <Box sx={{ width: 44 }} />
    </Box>
  );
}

/** Dar ekran alt sekme çubuğu: yalnızca ikon, seçiliyken dolu; rozet ikonun köşesinde. */
export function BottomTabs({ items }: { items: NavItem[] }) {
  const { pathname } = useLocation();
  if (items.length === 0) return null;

  return (
    <Box
      component="nav"
      aria-label="Alt menü"
      sx={{
        display: { xs: "flex", md: "none" },
        position: "fixed",
        left: 0,
        right: 0,
        bottom: 0,
        zIndex: (theme) => theme.zIndex.appBar,
        height: BOTTOM_TABS_HEIGHT,
        pb: "env(safe-area-inset-bottom)",
        boxSizing: "content-box",
        bgcolor: "background.default",
        borderTop: 1,
        borderColor: "divider",
      }}
    >
      {items.map((item) => {
        const active = isActivePath(pathname, item.path);
        const Icon = (active ? item.navIconActive : item.navIcon) ?? item.navIcon;
        const Badge = item.navBadge;
        return (
          <ButtonBase
            key={item.path}
            component={RouterLink}
            to={`/${item.path}`}
            aria-current={active ? "page" : undefined}
            sx={{
              flex: 1,
              position: "relative",
              color: active ? "text.primary" : "text.secondary",
            }}
          >
            {Icon ? <Icon aria-hidden sx={{ fontSize: 28 }} /> : null}
            <Box component="span" sx={visuallyHidden}>
              {item.navLabel}
            </Box>
            {Badge ? (
              <Box component="span" sx={{ position: "absolute", top: 4, left: "calc(50% + 4px)" }}>
                <Badge />
              </Box>
            ) : null}
          </ButtonBase>
        );
      })}
    </Box>
  );
}

/** Dar ekranda sağ altta yüzen "+" düğmesi; İlan ver / Etkinlik oluştur / Dilekçe yaz. */
export function ComposeFab() {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  return (
    <>
      <Fab
        color="primary"
        aria-label="Oluştur"
        onClick={(event) => setAnchor(event.currentTarget)}
        sx={{
          display: { xs: "inline-flex", md: "none" },
          position: "fixed",
          right: 16,
          bottom: `calc(${BOTTOM_TABS_HEIGHT + 16}px + env(safe-area-inset-bottom))`,
        }}
      >
        <AddIcon aria-hidden />
      </Fab>
      <ComposeMenu anchorEl={anchor} onClose={() => setAnchor(null)} />
    </>
  );
}
