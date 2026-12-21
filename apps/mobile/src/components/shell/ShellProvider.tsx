import { useCallback, useMemo, useState, type ReactNode } from "react";
import { StyleSheet, View } from "react-native";

import { AppearanceSheet } from "./AppearanceSheet";
import { QuickAccessSheet } from "./QuickAccessSheet";
import { ShellContext } from "./ShellContext";
import { SideDrawer } from "./SideDrawer";

/**
 * Girişli kabuk (#362): X tarzı soldan açılan menü, sağ üstten açılan hızlı geçiş paneli ve
 * görünüm penceresi. Sekmelerin üstüne çizilir; üst çubuktaki düğmeler ilgili paneli açar.
 */
export function ShellProvider({ children }: { children: ReactNode }) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [quickOpen, setQuickOpen] = useState(false);
  const [appearanceOpen, setAppearanceOpen] = useState(false);

  const openDrawer = useCallback(() => {
    setQuickOpen(false);
    setDrawerOpen(true);
  }, []);
  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  const openQuick = useCallback(() => {
    setDrawerOpen(false);
    setQuickOpen(true);
  }, []);
  const closeQuick = useCallback(() => setQuickOpen(false), []);
  const openAppearance = useCallback(() => {
    setDrawerOpen(false);
    setQuickOpen(false);
    setAppearanceOpen(true);
  }, []);

  const value = useMemo(
    () => ({ drawerOpen, openDrawer, closeDrawer, openQuick, openAppearance }),
    [drawerOpen, openDrawer, closeDrawer, openQuick, openAppearance],
  );

  return (
    <ShellContext.Provider value={value}>
      <View style={styles.root}>
        {children}
        <SideDrawer open={drawerOpen} onOpen={openDrawer} onClose={closeDrawer} />
        <QuickAccessSheet visible={quickOpen} onClose={closeQuick} />
        <AppearanceSheet visible={appearanceOpen} onClose={() => setAppearanceOpen(false)} />
      </View>
    </ShellContext.Provider>
  );
}

const styles = StyleSheet.create({ root: { flex: 1 } });
