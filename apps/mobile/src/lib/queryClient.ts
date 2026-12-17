/**
 * TanStack Query ayarları. 401 ve token yenileme paylaşılan istemcide çözülür; burada yalnızca
 * ağ hataları için tek bir yeniden deneme yapılır. Değişiklik istekleri (mutation) yinelenmez,
 * aynı kayıt iki kez oluşmasın.
 */
import { QueryClient } from "@tanstack/react-query";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: 1, staleTime: 30_000 },
      mutations: { retry: 0 },
    },
  });
}
