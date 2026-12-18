import MenuIcon from "@mui/icons-material/Menu";
import {
  AppBar,
  Box,
  Button,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemText,
  Toolbar,
  Typography,
} from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, Outlet } from "react-router-dom";

import { featureRoutes } from "./featureRoutes";

const navItems = featureRoutes.filter((route) => route.navLabel);

export function AppShell() {
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <Box sx={{ display: "flex", minHeight: "100dvh" }}>
      <AppBar position="fixed">
        <Toolbar>
          <IconButton
            color="inherit"
            edge="start"
            onClick={() => setDrawerOpen(true)}
            sx={{ display: { md: "none" }, mr: 1 }}
            aria-label="Menüyü aç"
          >
            <MenuIcon />
          </IconButton>
          <Typography variant="h6" component="div" sx={{ fontWeight: 700 }}>
            HiveITU
          </Typography>
          <Box sx={{ display: { xs: "none", md: "flex" }, gap: 1, ml: 3 }}>
            {navItems.map((item) => (
              <Button
                key={item.path}
                color="inherit"
                component={RouterLink}
                to={`/${item.path}`}
                sx={{ gap: 1 }}
              >
                {item.navLabel}
                {item.navBadge ? <item.navBadge /> : null}
              </Button>
            ))}
          </Box>
        </Toolbar>
      </AppBar>

      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)}>
        <Box sx={{ width: 260 }} role="presentation">
          <List>
            {navItems.map((item) => (
              <ListItemButton
                key={item.path}
                component={RouterLink}
                to={`/${item.path}`}
                onClick={() => setDrawerOpen(false)}
              >
                <ListItemText primary={item.navLabel} />
                {item.navBadge ? <item.navBadge /> : null}
              </ListItemButton>
            ))}
          </List>
        </Box>
      </Drawer>

      <Box component="main" sx={{ flexGrow: 1, p: 2, width: "100%" }}>
        <Toolbar />
        <Outlet />
      </Box>
    </Box>
  );
}
