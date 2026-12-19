import { useCallback, useMemo, useState, type ReactNode } from "react";
import { StyleSheet, View } from "react-native";

import { AppearanceSheet } from "./AppearanceSheet";
import { ShellContext } from "./ShellContext";
import { SideDrawer } from "./SideDrawer";

/**
 * Girişli kabuk (#362): X tarzı soldan açılan menü ve görünüm penceresi. Sekmelerin üstüne
 * çizilir; üst çubuktaki profil düğmesi ya da sol kenardan kaydırma menüyü açar.
 */
export function ShellProvider({ children }: { children: ReactNode }) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [appearanceOpen, setAppearanceOpen] = useState(false);

  const openDrawer = useCallback(() => setDrawerOpen(true), []);
  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  const openAppearance = useCallback(() => {
    setDrawerOpen(false);
    setAppearanceOpen(true);
  }, []);

  const value = useMemo(
    () => ({ drawerOpen, openDrawer, closeDrawer, openAppearance }),
    [drawerOpen, openDrawer, closeDrawer, openAppearance],
  );

  return (
    <ShellContext.Provider value={value}>
      <View style={styles.root}>
        {children}
        <SideDrawer open={drawerOpen} onOpen={openDrawer} onClose={closeDrawer} />
        <AppearanceSheet visible={appearanceOpen} onClose={() => setAppearanceOpen(false)} />
      </View>
    </ShellContext.Provider>
  );
}

const styles = StyleSheet.create({ root: { flex: 1 } });
