import DarkModeOutlined from "@mui/icons-material/DarkModeOutlined";
import Logout from "@mui/icons-material/Logout";
import ContrastOutlined from "@mui/icons-material/ContrastOutlined";
import { Box, Divider, Drawer, IconButton, List, ListItemButton, Typography } from "@mui/material";
import type { components } from "@hiveitu/shared";
import { useLocation } from "react-router-dom";

import { NavLinkItem } from "./NavLinkItem";
import { isActivePath, type NavItem } from "./navItems";
import { handleOf } from "./session";
import { UserAvatar } from "./UserAvatar";

type UserOut = components["schemas"]["UserOut"];
type ProfileOut = components["schemas"]["ProfileOut"];

/**
 * Dar ekranda soldan açılan menü (#363, X mobil düzeni): profil başlığı (avatar, ad,
 * @kullanıcı, rozet/topluluk sayısı), tüm bağlantılar, Görünüm ve Çıkış; altta tema düğmesi.
 */
export function NavDrawer({
  open,
  onClose,
  items,
  signedIn,
  user,
  profile,
  onAppearance,
  onSignOut,
}: {
  open: boolean;
  onClose: () => void;
  items: NavItem[];
  signedIn: boolean;
  user: UserOut | undefined;
  profile: ProfileOut | undefined;
  onAppearance: () => void;
  onSignOut: () => void;
}) {
  const { pathname } = useLocation();

  return (
    <Drawer
      open={open}
      onClose={onClose}
      slotProps={{ paper: { sx: { width: "min(320px, 85vw)", borderRight: 1, borderColor: "divider" } } }}
    >
      <Box sx={{ display: "flex", flexDirection: "column", minHeight: "100%", px: 2, py: 2 }}>
        {signedIn ? (
          <Box sx={{ px: 1, pb: 1 }}>
            <UserAvatar name={user?.full_name} size={44} />
            <Typography sx={{ mt: 1.5, fontWeight: 700, fontSize: 18 }} noWrap>
              {user?.full_name ?? ""}
            </Typography>
            <Typography color="text.secondary" noWrap>
              {handleOf(user?.email)}
            </Typography>
            {profile ? (
              <Box sx={{ display: "flex", gap: 2, mt: 1 }}>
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
        ) : (
          <Typography sx={{ px: 1.5, pb: 1, fontWeight: 800, fontSize: 22, color: "primary.main" }}>
            HiveITU
          </Typography>
        )}

        <Divider sx={{ my: 1 }} />
        <List disablePadding>
          {items.map((item) => (
            <NavLinkItem
              key={item.path}
              item={item}
              active={isActivePath(pathname, item.path)}
              onClick={onClose}
            />
          ))}
        </List>
        <Divider sx={{ my: 1 }} />
        <List disablePadding>
          <ListItemButton onClick={onAppearance} sx={{ minHeight: 44, gap: 1.5, borderRadius: 2 }}>
            <ContrastOutlined aria-hidden />
            Görünüm
          </ListItemButton>
          {signedIn ? (
            <ListItemButton
              onClick={onSignOut}
              sx={{ minHeight: 44, gap: 1.5, borderRadius: 2, color: "error.main", fontWeight: 600 }}
            >
              <Logout aria-hidden />
              Çıkış yap
            </ListItemButton>
          ) : null}
        </List>
        <Box sx={{ flexGrow: 1 }} />
        <IconButton aria-label="Tema seç" onClick={onAppearance} sx={{ alignSelf: "flex-start", width: 44, height: 44 }}>
          <DarkModeOutlined aria-hidden />
        </IconButton>
      </Box>
    </Drawer>
  );
}
