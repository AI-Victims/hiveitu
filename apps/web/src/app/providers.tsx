import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { AppThemeProvider } from "./themePreference";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
    mutations: {
      // Varsayılan kip çevrimdışıyken işlemi bekletir: düğme takılı kalır, hata görünmez ve işlem
      // bağlantı gelince kullanıcıdan habersiz gönderilir (#457).
      networkMode: "always",
    },
  },
});

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <AppThemeProvider>
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    </AppThemeProvider>
  );
}
