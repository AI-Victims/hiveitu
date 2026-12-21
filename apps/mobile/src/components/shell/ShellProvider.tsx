import { useCallback, useMemo, useState, type ReactNode } from "react";
import { StyleSheet, View } from "react-native";

import { QuickAccessSheet } from "./QuickAccessSheet";
import { ShellContext } from "./ShellContext";

/** Sağ üstten açılan ana mobil navigasyon ve görünüm paneli. */
export function ShellProvider({ children }: { children: ReactNode }) {
  const [quickOpen, setQuickOpen] = useState(false);
  const openQuick = useCallback(() => setQuickOpen(true), []);
  const closeQuick = useCallback(() => setQuickOpen(false), []);
  const value = useMemo(() => ({ openQuick }), [openQuick]);

  return (
    <ShellContext.Provider value={value}>
      <View style={styles.root}>
        {children}
        <QuickAccessSheet visible={quickOpen} onClose={closeQuick} />
      </View>
    </ShellContext.Provider>
  );
}

const styles = StyleSheet.create({ root: { flex: 1 } });
