import AddIcon from "@mui/icons-material/Add";
import GridViewRounded from "@mui/icons-material/GridViewRounded";
import { Box, ButtonBase, Fab, IconButton, Typography, useTheme } from "@mui/material";
import { alpha } from "@mui/material/styles";
import { useState } from "react";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { ComposeMenu } from "./ComposeMenu";
import { isActivePath, type NavItem } from "./navItems";

/** Alt sekme çubuğunun yüksekliği; içerik ve "+" düğmesi bunun üstünde kalır. */
export const BOTTOM_TABS_HEIGHT = 60;

/**
 * Dar ekran üst çubuğu (#363, X mobil düzeni): ortada logo, sağda hızlı geçiş düğmesi.
 * Kaydırma sırasında yarı saydam zemin bulanıklaşır.
 */
export function MobileTopBar({ onOpenQuickAccess }: { onOpenQuickAccess: () => void }) {
  const theme = useTheme();
  return (
    <Box
      component="header"
      sx={{
        display: { xs: "flex", md: "none" },
        position: "sticky",
        top: 0,
        zIndex: (theme) => theme.zIndex.appBar,
        alignItems: "center",
        minHeight: 52,
        px: 1,
        bgcolor: alpha(theme.palette.background.default, 0.82),
        backdropFilter: "blur(12px)",
        WebkitBackdropFilter: "blur(12px)",
        borderBottom: 1,
        borderColor: alpha(theme.palette.divider, 0.65),
      }}
    >
      <Box sx={{ width: 44 }} />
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
      <IconButton
        aria-label="Hızlı geçiş menüsünü aç"
        onClick={onOpenQuickAccess}
        sx={{ width: 44, height: 44, color: "text.primary" }}
      >
        <GridViewRounded aria-hidden sx={{ fontSize: 22 }} />
      </IconButton>
    </Box>
  );
}

/** Dar ekran alt sekme çubuğu: ikon + kısa etiket; aktif sekme tema vurgu rengindedir. */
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
              minWidth: 0,
              minHeight: 44,
              position: "relative",
              px: 0.5,
              py: 0.5,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 0.25,
              color: active ? "primary.main" : "text.secondary",
            }}
          >
            {Icon ? <Icon aria-hidden sx={{ fontSize: 24 }} /> : null}
            <Box
              component="span"
              sx={{
                fontSize: 11,
                lineHeight: 1.2,
                fontWeight: active ? 700 : 500,
                maxWidth: "100%",
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
              }}
            >
              {item.navLabel}
            </Box>
            {Badge ? (
              <Box component="span" sx={{ position: "absolute", top: 2, left: "calc(50% + 6px)" }}>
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
