import AddIcon from "@mui/icons-material/Add";
import MoreHorizIcon from "@mui/icons-material/MoreHoriz";
import ContrastOutlined from "@mui/icons-material/ContrastOutlined";
import Logout from "@mui/icons-material/Logout";
import {
  Box,
  Button,
  ButtonBase,
  Divider,
  List,
  ListItemIcon,
  Menu,
  MenuItem,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useLocation } from "react-router-dom";

import { ComposeMenu } from "./ComposeMenu";
import { NavLinkItem, visuallyHidden } from "./NavLinkItem";
import { isActivePath, type NavItem } from "./navItems";
import { handleOf } from "./session";
import { UserAvatar } from "./UserAvatar";

interface SideNavProps {
  items: NavItem[];
  signedIn: boolean;
  user: { full_name: string; email: string } | undefined;
  onAppearance: () => void;
  onSignOut: () => void;
}

/**
 * Masaüstü sol menü (#363, X web düzeni): logo, ikonlu bağlantılar, "Oluştur" düğmesi ve en
 * altta profil kartı. Geniş ekranda ikon + yazı, tablet genişliğinde yalnızca ikon.
 */
export function SideNav({ items, signedIn, user, onAppearance, onSignOut }: SideNavProps) {
  const { pathname } = useLocation();
  const [composeAnchor, setComposeAnchor] = useState<HTMLElement | null>(null);
  const [accountAnchor, setAccountAnchor] = useState<HTMLElement | null>(null);

  return (
    <Box
      component="nav"
      aria-label="Ana menü"
      sx={{
        display: { xs: "none", md: "flex" },
        flexDirection: "column",
        position: "sticky",
        top: 0,
        height: "100dvh",
        flexShrink: 0,
        width: { md: 88, lg: 275, xl: 300 },
        px: { md: 1, lg: 2 },
        py: 1,
        alignItems: { md: "center", lg: "stretch" },
        overflowY: "auto",
      }}
    >
      <ButtonBase
        component={RouterLink}
        to="/"
        aria-label="HiveITU ana sayfa"
        sx={{ alignSelf: { md: "center", lg: "flex-start" }, borderRadius: 9999, px: 1.5, minHeight: 52 }}
      >
        <Typography component="span" sx={{ fontWeight: 800, fontSize: 24, color: "primary.main" }}>
          <Box component="span" sx={{ display: { md: "none", lg: "inline" } }}>
            HiveITU
          </Box>
          <Box component="span" aria-hidden sx={{ display: { md: "inline", lg: "none" } }}>
            H
          </Box>
        </Typography>
      </ButtonBase>

      <List disablePadding sx={{ display: "flex", flexDirection: "column", alignItems: { md: "center", lg: "flex-start" } }}>
        {items.map((item) => (
          <NavLinkItem
            key={item.path}
            item={item}
            active={isActivePath(pathname, item.path)}
            compactAt="md"
          />
        ))}
      </List>

      {signedIn ? (
        <>
          <Button
            variant="contained"
            size="large"
            onClick={(event) => setComposeAnchor(event.currentTarget)}
            aria-label="Oluştur"
            sx={{ mt: 2, minHeight: 52, minWidth: 52, px: { md: 0, lg: 3 }, fontSize: 17 }}
          >
            <AddIcon aria-hidden sx={{ display: { md: "inline-block", lg: "none" } }} />
            <Box component="span" sx={{ display: { md: "none", lg: "inline" } }}>
              Oluştur
            </Box>
          </Button>
          <ComposeMenu anchorEl={composeAnchor} onClose={() => setComposeAnchor(null)} />
        </>
      ) : null}

      <Box sx={{ flexGrow: 1 }} />

      {signedIn ? (
        <>
          <ButtonBase
            aria-label="Hesap menüsü"
            aria-haspopup="menu"
            onClick={(event) => setAccountAnchor(event.currentTarget)}
            sx={{
              borderRadius: 9999,
              p: 1.5,
              gap: 1.5,
              justifyContent: "flex-start",
              textAlign: "left",
              "&:hover": { bgcolor: "action.hover" },
            }}
          >
            <UserAvatar name={user?.full_name} />
            <Box sx={(theme) => ({ minWidth: 0, flexGrow: 1, [theme.breakpoints.only("md")]: visuallyHidden })}>
              <Typography noWrap sx={{ fontWeight: 700 }}>
                {user?.full_name ?? ""}
              </Typography>
              <Typography noWrap color="text.secondary">
                {handleOf(user?.email)}
              </Typography>
            </Box>
            <MoreHorizIcon aria-hidden sx={{ display: { md: "none", lg: "inline-block" } }} />
          </ButtonBase>
          <Menu
            slotProps={{ paper: { sx: { minWidth: 220 } } }}
            anchorEl={accountAnchor}
            open={accountAnchor !== null}
            onClose={() => setAccountAnchor(null)}
            anchorOrigin={{ vertical: "top", horizontal: "left" }}
            transformOrigin={{ vertical: "bottom", horizontal: "left" }}
          >
            <MenuItem
              sx={{ minHeight: 44 }}
              onClick={() => {
                setAccountAnchor(null);
                onAppearance();
              }}
            >
              <ListItemIcon>
                <ContrastOutlined fontSize="small" aria-hidden />
              </ListItemIcon>
              Görünüm
            </MenuItem>
            <Divider />
            {/* Çıkış (#367): solda ikon, ikisi de kırmızı; tehlikeli eylem olduğu belli olsun. */}
            <MenuItem
              sx={{ minHeight: 44, color: "error.main", fontWeight: 600 }}
              onClick={() => {
                setAccountAnchor(null);
                onSignOut();
              }}
            >
              <ListItemIcon sx={{ color: "inherit" }}>
                <Logout fontSize="small" aria-hidden />
              </ListItemIcon>
              Çıkış yap
            </MenuItem>
          </Menu>
        </>
      ) : (
        <Button
          color="inherit"
          onClick={onAppearance}
          aria-label="Görünüm"
          startIcon={<ContrastOutlined aria-hidden />}
          sx={{ alignSelf: { md: "center", lg: "flex-start" }, "& .MuiButton-startIcon": { mr: { md: 0, lg: 1 } } }}
        >
          <Box component="span" sx={{ display: { md: "none", lg: "inline" } }}>
            Görünüm
          </Box>
        </Button>
      )}
    </Box>
  );
}
