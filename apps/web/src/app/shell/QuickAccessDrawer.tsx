import AccessibilityNewOutlined from "@mui/icons-material/AccessibilityNewOutlined";
import Bookmark from "@mui/icons-material/Bookmark";
import BookmarkBorder from "@mui/icons-material/BookmarkBorder";
import Close from "@mui/icons-material/Close";
import SettingsOutlined from "@mui/icons-material/SettingsOutlined";
import {
  Box,
  Button,
  Divider,
  Drawer,
  FormControlLabel,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  Stack,
  Switch,
  Typography,
} from "@mui/material";
import type { components } from "@hiveitu/shared";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { useThemePreference } from "../themePreference";
import { AppearanceControls } from "./AppearanceControls";
import { isActivePath, type NavItem } from "./navItems";
import { handleOf } from "./session";
import { UserAvatar } from "./UserAvatar";

type UserOut = components["schemas"]["UserOut"];
type ProfileOut = components["schemas"]["ProfileOut"];

/**
 * Dar ekranda sağ üstteki hızlı geçiş paneli: tüm ana bölümler, paylaşılan görünüm
 * kontrolleri, büyük metin tercihi ve tam ayarlar sayfası. MUI Drawer; dışarı tıklama,
 * Esc, odak tuzağı ve arka plan kaydırma kilidini sağlar.
 */
export function QuickAccessDrawer({
  open,
  onClose,
  items,
  signedIn,
  user,
  profile,
}: {
  open: boolean;
  onClose: () => void;
  items: NavItem[];
  signedIn: boolean;
  user: UserOut | undefined;
  profile: ProfileOut | undefined;
}) {
  const { pathname, search } = useLocation();
  const { largeText, setLargeText } = useThemePreference();
  const isEmbedMode = pathname === "/embed" || pathname.startsWith("/embed/");
  const onMyList = pathname === "/courses" && new URLSearchParams(search).get("tab") === "mine";

  const entries = items
    .filter((item) => item.path !== "auth/account")
    .flatMap((item) => {
      const base = {
        key: item.path,
        label: item.navLabel,
        to: `/${item.path}`,
        icon: item.navIcon,
        iconActive: item.navIconActive,
        badge: item.navBadge,
        active:
          item.path === "courses"
            ? isActivePath(pathname, item.path) && !onMyList
            : isActivePath(pathname, item.path),
      };
      if (item.path !== "courses" || !signedIn) {
        return [base];
      }
      return [
        base,
        {
          key: "courses-mine",
          label: "Listem",
          to: "/courses?tab=mine",
          icon: BookmarkBorder,
          iconActive: Bookmark,
          badge: undefined,
          active: onMyList,
        },
      ];
    });

  return (
    <Drawer
      open={open}
      onClose={onClose}
      anchor="bottom"
      aria-labelledby="quick-access-title"
      slotProps={{
        paper: {
          sx: {
            width: "100%",
            maxWidth: { sm: 560 },
            mx: "auto",
            maxHeight: "88dvh",
            overflow: "hidden",
            borderRadius: "16px 16px 0 0",
            borderTop: 1,
            borderColor: "divider",
            bgcolor: "background.default",
            backgroundImage: "none",
          },
        },
      }}
    >
      <Box sx={{ display: "flex", flexDirection: "column", maxHeight: "88dvh" }}>
        <Box sx={{ pt: 1, px: 2 }}>
          <Box
            aria-hidden
            sx={{ width: 40, height: 4, borderRadius: 2, bgcolor: "text.disabled", mx: "auto", mb: 0.5 }}
          />
          <Stack
            component="header"
            direction="row"
            alignItems="center"
            justifyContent="space-between"
            sx={{ pb: 1, borderBottom: 1, borderColor: "divider" }}
          >
            <Typography id="quick-access-title" variant="h6" component="h2" sx={{ fontWeight: 700 }}>
              Hızlı geçiş
            </Typography>
            <IconButton
              aria-label="Hızlı geçiş menüsünü kapat"
              onClick={onClose}
              sx={{ width: 44, height: 44 }}
            >
              <Close aria-hidden />
            </IconButton>
          </Stack>
        </Box>

        <Box sx={{ flexGrow: 1, overflowY: "auto", px: 2, py: 1.5 }}>
          {signedIn ? (
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1.5,
                pb: 1.5,
                mb: 1.5,
                borderBottom: 1,
                borderColor: "divider",
              }}
            >
              <UserAvatar name={user?.full_name} size={44} />
              <Box sx={{ minWidth: 0, flexGrow: 1 }}>
                <Typography noWrap sx={{ fontWeight: 700, fontSize: 16 }}>
                  {user?.full_name ?? ""}
                </Typography>
                <Typography noWrap color="text.secondary" sx={{ fontSize: 14 }}>
                  {handleOf(user?.email)}
                </Typography>
                {profile ? (
                  <Box
                    component="span"
                    aria-label={`${profile.badges.length} rozet, ${profile.communities.length} topluluk`}
                    sx={{ display: "flex", gap: 2, mt: 0.5 }}
                  >
                    <Typography variant="body2" color="text.secondary">
                      <Box component="strong" sx={{ color: "text.primary" }}>
                        {profile.badges.length}
                      </Box>{" "}
                      Rozet
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      <Box component="strong" sx={{ color: "text.primary" }}>
                        {profile.communities.length}
                      </Box>{" "}
                      Topluluk
                    </Typography>
                  </Box>
                ) : null}
              </Box>
            </Box>
          ) : null}

          <Typography variant="overline" color="text.secondary">
            Bölümler
          </Typography>
          <List disablePadding aria-label="Hızlı bölüm bağlantıları">
            {entries.map((entry) => {
              const Icon = (entry.active ? entry.iconActive : entry.icon) ?? entry.icon;
              const Badge = entry.badge;
              return (
                <ListItemButton
                  key={entry.key}
                  component={RouterLink}
                  to={entry.to}
                  onClick={onClose}
                  aria-current={entry.active ? "page" : undefined}
                  sx={{
                    minHeight: 44,
                    borderRadius: 2,
                    mb: 0.5,
                    gap: 1.5,
                    color: "text.primary",
                    fontWeight: entry.active ? 700 : 500,
                    bgcolor: entry.active
                      ? (theme) => theme.palette.action.selected
                      : "transparent",
                    "&:hover": { bgcolor: "action.hover" },
                  }}
                >
                  {Icon ? (
                    <ListItemIcon
                      sx={{ minWidth: 0, color: entry.active ? "primary.main" : "text.secondary" }}
                    >
                      <Icon fontSize="small" aria-hidden />
                    </ListItemIcon>
                  ) : null}
                  <Box
                    component="span"
                    sx={{
                      flexGrow: 1,
                      minWidth: 0,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {entry.label}
                  </Box>
                  {Badge ? <Badge /> : null}
                </ListItemButton>
              );
            })}
          </List>

          {!isEmbedMode ? (
            <>
              <Divider sx={{ my: 2 }} />
              <Typography variant="overline" color="text.secondary">
                Görünüm
              </Typography>
              <AppearanceControls idPrefix="quick" />
            </>
          ) : null}

          <Divider sx={{ my: 2 }} />
          <Typography
            variant="overline"
            color="text.secondary"
            sx={{ display: "flex", alignItems: "center", gap: 0.5 }}
          >
            <AccessibilityNewOutlined fontSize="small" aria-hidden />
            Erişilebilirlik
          </Typography>
          <FormControlLabel
            label="Büyük metin"
            labelPlacement="start"
            control={
              <Switch
                checked={largeText}
                onChange={(event) => setLargeText(event.target.checked)}
                slotProps={{ input: { "aria-label": "Büyük metin" } }}
              />
            }
            sx={{
              ml: 0,
              mr: 0,
              width: "100%",
              minHeight: 44,
              justifyContent: "space-between",
            }}
          />
        </Box>

        {signedIn ? (
          <Box sx={{ p: 2, borderTop: 1, borderColor: "divider" }}>
            <Button
              component={RouterLink}
              to="/auth/account"
              onClick={onClose}
              variant="outlined"
              fullWidth
              startIcon={<SettingsOutlined aria-hidden />}
              sx={{ minHeight: 44 }}
            >
              Tüm ayarlar
            </Button>
          </Box>
        ) : null}
      </Box>
    </Drawer>
  );
}
