import { createContext, useContext } from "react";

export interface ShellContextValue {
  /** Sağ üstteki hızlı geçiş panelini açar. */
  openQuick: () => void;
}

export const ShellContext = createContext<ShellContextValue>({
  openQuick: () => undefined,
});

/** Mobil hızlı geçiş panelinin durumu. */
export function useShell(): ShellContextValue {
  return useContext(ShellContext);
}
