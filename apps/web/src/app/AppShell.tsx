import { Box } from "@mui/material";
import { useMemo, useState } from "react";
import { Outlet } from "react-router-dom";

import { featureRoutes } from "./featureRoutes";
import { AppearanceDialog } from "./shell/AppearanceDialog";
import { BOTTOM_TABS_HEIGHT, BottomTabs, ComposeFab, MobileTopBar } from "./shell/MobileBars";
import { NavDrawer } from "./shell/NavDrawer";
import { navItemsOf, visibleFor } from "./shell/navItems";
import { RightRail } from "./shell/RightRail";
import { useCurrentUser, useSignedIn, useSignOut } from "./shell/session";
import { SideNav } from "./shell/SideNav";

const allNavItems = navItemsOf(featureRoutes);

/**
 * Uygulama kabuğu (HOT), X web düzeni (#363):
 * - Masaüstü (≥ md): solda ikonlu dikey menü, ortada içerik sütunu; geniş ekranda (≥ lg, oturum
 *   açıkken) sağda "Bugün" ve "Son bildirimler" sütunu (#367).
 * - Dar ekran: üstte avatar + logo, altta ikonlu sekmeler, sağ altta "+" ve soldan açılan menü.
 * Menü öğeleri feature'ların `routes.tsx` dosyalarından gelir (`navLabel`, `navIcon`, `navOrder`).
 */
export function AppShell() {
  const signedIn = useSignedIn();
  const { user, profile } = useCurrentUser(signedIn);
  const signOut = useSignOut();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [appearanceOpen, setAppearanceOpen] = useState(false);

  const roles = user?.roles;
  const items = useMemo(() => visibleFor(allNavItems, signedIn, roles), [signedIn, roles]);
  const tabs = useMemo(() => items.filter((item) => item.navTab), [items]);

  const openAppearance = () => {
    setDrawerOpen(false);
    setAppearanceOpen(true);
  };
  const handleSignOut = () => {
    setDrawerOpen(false);
    void signOut();
  };

  return (
    <Box sx={{ display: "flex", justifyContent: "center", minHeight: "100dvh", bgcolor: "background.default" }}>
      <SideNav
        items={items}
        signedIn={signedIn}
        user={user}
        onAppearance={openAppearance}
        onSignOut={handleSignOut}
      />

      <Box
        sx={{
          flexGrow: 1,
          minWidth: 0,
          maxWidth: { md: 920, lg: 760, xl: 1000 },
          borderLeft: { md: 1 },
          borderRight: { md: 1 },
          borderColor: { md: "divider" },
        }}
      >
        <MobileTopBar
          userName={user?.full_name}
          signedIn={signedIn}
          onOpenMenu={() => setDrawerOpen(true)}
        />
        <Box
          component="main"
          sx={{
            p: 2,
            pb: { xs: `calc(${BOTTOM_TABS_HEIGHT + 16}px + env(safe-area-inset-bottom))`, md: 2 },
          }}
        >
          <Outlet />
        </Box>
      </Box>

      {signedIn ? <RightRail /> : null}

      <BottomTabs items={tabs} />
      {signedIn ? <ComposeFab /> : null}

      <NavDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        items={items}
        signedIn={signedIn}
        user={user}
        profile={profile}
        onAppearance={openAppearance}
        onSignOut={handleSignOut}
      />
      <AppearanceDialog open={appearanceOpen} onClose={() => setAppearanceOpen(false)} />
    </Box>
  );
}
