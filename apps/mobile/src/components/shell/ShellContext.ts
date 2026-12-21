import { createContext, useContext } from "react";

export interface ShellContextValue {
  drawerOpen: boolean;
  openDrawer: () => void;
  closeDrawer: () => void;
  /** Sağ üstteki hızlı geçiş panelini açar; yan menü açıksa kapatır. */
  openQuick: () => void;
  /** Görünüm (tema) seçim penceresini açar; yan menü açıksa kapatır. */
  openAppearance: () => void;
}

export const ShellContext = createContext<ShellContextValue>({
  drawerOpen: false,
  openDrawer: () => undefined,
  closeDrawer: () => undefined,
  openQuick: () => undefined,
  openAppearance: () => undefined,
});

/** Üst çubuk, yan menü ve görünüm penceresinin ortak durumu (#362). */
export function useShell(): ShellContextValue {
  return useContext(ShellContext);
}
