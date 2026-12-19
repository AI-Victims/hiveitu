import { useSyncExternalStore } from "react";

/**
 * Dersler sekmesinde (courses-webview) açık olan bölüm (#370). Yan menü, bulunulan bölümü vurgulamak için okur.
 * Yalnızca bölüm anahtarı tutulur; WebView ya da oturum bilgisi taşımaz.
 */
let current: string | null = null;
const listeners = new Set<() => void>();

export function setCurrentCourseSection(key: string | null): void {
  if (key === current) return;
  current = key;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useCurrentCourseSection(): string | null {
  return useSyncExternalStore(subscribe, () => current);
}
