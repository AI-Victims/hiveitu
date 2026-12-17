/**
 * TanStack Query ayarları. 401 ve token yenileme paylaşılan istemcide çözülür; burada yalnızca
 * ağ hataları için tek bir yeniden deneme yapılır. Değişiklik istekleri (mutation) yinelenmez,
 * aynı kayıt iki kez oluşmasın.
 *
 * Uygulamanın ön planda olup olmadığı `AppState`'ten okunur (ADR-0009 §2.3): arka plandayken
 * `refetchInterval` durur, öne gelince eskimiş sorgular yenilenir. React Native'de `window` odak
 * olayı olmadığından TanStack bunu kendiliğinden bilmez.
 */
import { focusManager, QueryClient } from "@tanstack/react-query";
import { AppState, Platform } from "react-native";

/**
 * `focusManager`'ı `AppState`'e bağlar. `setEventListener` önceki dinleyiciyi temizlediği için
 * tekrar çağrılsa da tek abonelik kalır. Web'de TanStack'in kendi `visibilitychange` dinleyicisi
 * geçerlidir.
 */
export function connectAppFocus(platform: typeof Platform.OS = Platform.OS): void {
  if (platform === "web") return;
  focusManager.setEventListener((setFocused) => {
    const subscription = AppState.addEventListener("change", (state) => {
      setFocused(state === "active");
    });
    return () => subscription.remove();
  });
}

export function createQueryClient(): QueryClient {
  connectAppFocus();
  return new QueryClient({
    defaultOptions: {
      queries: { retry: 1, staleTime: 30_000 },
      mutations: { retry: 0 },
    },
  });
}
